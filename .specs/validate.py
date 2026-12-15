"""Валидатор спецификаций Specs Driven Development для scenarAIst.
Проверяет:
1. Целостность specgraph.json (все зависимости существуют)
2. Синхронизацию спецификаций с исходным кодом
3. Полноту описания публичных API
4. Корректность YAML-формата спецификаций
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

BASE_DIR = Path(__file__).resolve().parent
META_PATH = BASE_DIR / "_meta.yaml"
GRAPH_PATH = BASE_DIR / "specgraph.json"

# Паттерны для извлечения публичных API из исходного кода
RE_CLASS = re.compile(r"^(class\s+(\w+))", re.MULTILINE)
RE_FUNCTION = re.compile(r"^(def\s+(\w+))", re.MULTILINE)
RE_PROPERTY = re.compile(r"^\s{4,}(\w+)\s*:", re.MULTILINE)  # атрибуты класса
RE_PUBLIC_METHOD = re.compile(r"^\s{4,}def\s+(\w+)\(", re.MULTILINE)
RE_FIELD = re.compile(r"^\s+(\w+)\s*:\s*(?:[a-zA-Z]|Field|Optional|Annotated)", re.MULTILINE)


@dataclass
class SpecError:
    """Ошибка валидации спецификации."""

    spec: str
    level: str  # "error", "warning", "info"
    message: str

    @property
    def is_fatal(self) -> bool:
        return self.level == "error"

    def __str__(self) -> str:
        return f"[{self.level.upper()}] {self.spec}: {self.message}"


@dataclass
class ValidationResult:
    """Результат валидации."""

    errors: list[SpecError] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not any(e.is_fatal for e in self.errors)

    def add(self, spec: str, level: str, message: str) -> None:
        self.errors.append(SpecError(spec=spec, level=level, message=message))


def load_meta() -> dict[str, Any]:
    """Загрузить мета-конфигурацию."""
    with META_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_specgraph() -> dict[str, Any]:
    """Загрузить граф зависимостей."""
    with GRAPH_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def load_spec(name: str) -> dict[str, Any]:
    """Загрузить спецификацию модуля."""
    spec_path = BASE_DIR / f"{name}.spec.yaml"
    if not spec_path.exists():
        return {}
    with spec_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def read_source(module_path: str) -> str:
    """Прочитать исходный код модуля."""
    src_path = Path(module_path)
    if not src_path.exists():
        return ""
    return src_path.read_text(encoding="utf-8")


def extract_classes(source: str) -> list[str]:
    """Извлечь имена публичных классов из исходного кода."""
    return [m.group(2) for m in RE_CLASS.finditer(source) if not m.group(2).startswith("_")]


def extract_functions(source: str) -> list[str]:
    """Извлечь имена публичных функций из исходного кода."""
    return [m.group(2) for m in RE_FUNCTION.finditer(source) if not m.group(2).startswith("_")]


def extract_public_methods(source: str) -> list[str]:
    """Извлечь имена публичных методов классов."""
    return [m.group(1) for m in RE_PUBLIC_METHOD.finditer(source) if not m.group(1).startswith("_")]


def extract_fields(source: str) -> list[str]:
    """Извлечь имена полей из исходного кода."""
    return [m.group(1) for m in RE_FIELD.finditer(source) if not m.group(1).startswith("_")]


def validate_specgraph_graph(result: ValidationResult) -> None:
    """Проверить целостность графа зависимостей."""
    graph = load_specgraph()
    nodes = graph.get("nodes", {})
    spec_names = set(nodes)

    # Проверяем, что все ноды существуют в specgraph
    for name in spec_names:
        spec = load_spec(name)
        if not spec:
            result.add(name, "error", f"Спецификация {name}.spec.yaml не найдена")

    # Проверяем зависимости
    for node_name, node_data in nodes.items():
        deps = node_data.get("dependencies", [])
        for dep in deps:
            if dep not in spec_names:
                result.add(
                    node_name,
                    "error",
                    f"Зависимость '{dep}' не найдена в specgraph",
                )

        # Проверяем depended_by
        depended_by = node_data.get("depended_by", [])
        for dep_by in depended_by:
            if dep_by not in spec_names:
                result.add(
                    node_name,
                    "error",
                    f"'depended_by' указывает на несуществующий узел '{dep_by}'",
                )

    # Проверяем двунаправленную согласованность
    for node_name, node_data in nodes.items():
        for dep in node_data.get("dependencies", []):
            dep_node = nodes.get(dep, {})
            if node_name not in dep_node.get("depended_by", []):
                result.add(
                    node_name,
                    "warning",
                    f"'{node_name}' зависит от '{dep}', но '{dep}' не указывает '{node_name}' в depended_by",
                )


def validate_spec_against_source(result: ValidationResult, name: str, spec: dict) -> None:
    """Сравнить спецификацию с исходным кодом."""
    module_path = spec.get("module", "")
    if not module_path:
        result.add(name, "warning", "Спецификация не содержит поля 'module'")
        return

    source = read_source(module_path)
    if not source:
        result.add(name, "error", f"Исходный код не найден: {module_path}")
        return

    # Извлекаем публичные API из кода
    code_classes = set(extract_classes(source))
    code_functions = set(extract_functions(source))

    # Проверяем спецификацию на наличие описаний API
    spec_content = yaml.dump(spec) if spec else ""

    # Проверяем классы
    for cls in code_classes:
        if cls not in spec_content:
            result.add(
                name,
                "warning",
                f"Класс '{cls}' есть в коде, но не описан в спецификации",
            )

    # Проверяем функции
    for func in code_functions:
        if func not in spec_content:
            result.add(
                name,
                "warning",
                f"Функция '{func}' есть в коде, но не описана в спецификации",
            )

    # Проверяем обязательные поля спецификации
    if spec:
        for required_field in ["module", "version", "last_updated", "status"]:
            if required_field not in spec:
                result.add(
                    name,
                    "error",
                    f"Спецификация не содержит обязательного поля '{required_field}'",
                )


def validate_sync(result: ValidationResult, _meta: dict, graph: dict) -> None:
    """Проверить синхронизацию спецификаций с графом."""
    # spec_order = meta.get("spec_order", [])
    nodes = graph.get("nodes", {})

    # Проверяем, что все ноды имеют спецификации
    for node_name in nodes:
        spec = load_spec(node_name)
        if not spec:
            result.add(node_name, "error", f"Отсутствует спецификация для узла '{node_name}'")

    # Проверяем, что спецификации не старше кода
    for node_name, node_data in nodes.items():
        module_path = node_data.get("file", "")
        spec = load_spec(node_name)
        last_updated = spec.get("last_updated", "")

        if module_path and last_updated:
            mod_path = Path(module_path)
            if mod_path.exists():
                mod_mtime = mod_path.stat().st_mtime
                mod_date = datetime.fromtimestamp(mod_mtime).strftime("%Y-%m-%d")
                if mod_date > last_updated:
                    result.add(
                        node_name,
                        "warning",
                        f"Модуль '{module_path}' изменён ({mod_date}), "
                        "но спецификация не обновлена (последнее: {last_updated})",
                    )


def validate_format(result: ValidationResult, name: str, spec: dict) -> None:
    """Проверить формат спецификации."""
    if not spec:
        return

    # Проверяем тип статуса
    status = spec.get("status", "")
    valid_statuses = {"draft", "review", "approved", "deprecated", "synced"}
    if status and status not in valid_statuses:
        result.add(
            name,
            "warning",
            f"Неизвестный статус спецификации: '{status}' (допустимые: {', '.join(sorted(valid_statuses))})",
        )

    # Проверяем версию
    version = spec.get("version", "")
    if version and not re.match(r"^\d+\.\d+$", version):
        result.add(
            name,
            "warning",
            f"Формат версии '{version}' не соответствует X.Y",
        )


def main() -> int:
    """Точка входа в валидатор."""
    print("=" * 60)
    print("Specs Driven Development — Валидатор спецификаций")
    print("=" * 60)

    result = ValidationResult()

    # Загружаем мета-конфигурацию и граф
    try:
        meta = load_meta()
    except FileNotFoundError:
        print("❌ META_PATH не найден:", META_PATH)
        return 1
    except yaml.YAMLError as e:
        print(f"❌ Ошибка парсинга _meta.yaml: {e}")
        return 1

    try:
        graph = load_specgraph()
    except json.JSONDecodeError as e:
        print(f"❌ Ошибка парсинга specgraph.json: {e}")
        return 1
    except FileNotFoundError:
        print("❌ GRAPH_PATH не найден:", GRAPH_PATH)
        return 1

    # Валидируем граф
    print("\n[1/3] Проверка целостности specgraph.json...")
    validate_specgraph_graph(result)

    # Валидируем форматы спецификаций
    print("[2/3] Проверка форматов спецификаций...")
    for node_name in graph.get("nodes", {}):
        spec = load_spec(node_name)
        validate_format(result, node_name, spec)

    # Валидируем синхронизацию со кодом
    print("[3/3] Проверка синхронизации спецификаций с кодом...")
    validate_sync(result, meta, graph)

    # Валидируем каждую спецификацию против исходного кода
    for node_name in graph.get("nodes", {}):
        spec = load_spec(node_name)
        validate_spec_against_source(result, node_name, spec)

    # Выводим результаты
    print("\n" + "=" * 60)
    if result.is_valid:
        print("✅ Все спецификации валидны")
    else:
        fatal_count = sum(1 for e in result.errors if e.is_fatal)
        warning_count = sum(1 for e in result.errors if not e.is_fatal)
        print(f"❌ Найдено {fatal_count} ошибок и {warning_count} предупреждений")

    for error in result.errors:
        print(f"  {error}")

    print("=" * 60)
    return 1 if not result.is_valid else 0


if __name__ == "__main__":
    sys.exit(main())
