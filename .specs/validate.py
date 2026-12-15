"""Validate references in the code-derived module specifications."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = Path(__file__).resolve().parent


def validate_spec(path: Path, seen_modules: set[str]) -> list[str]:
    """Check YAML structure and that documented symbols exist in the source module."""
    errors: list[str] = []
    try:
        spec: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        return [f"{path.name}: не удалось прочитать YAML: {error}"]

    if not isinstance(spec, dict):
        return [f"{path.name}: корень спецификации должен быть YAML-словарём."]

    module = spec.get("module")
    if not isinstance(module, str) or not module:
        return [f"{path.name}: требуется строковое поле module."]

    source_path = (ROOT / module).resolve()
    if not source_path.is_relative_to(ROOT) or not source_path.is_file():
        return [f"{path.name}: исходный модуль не найден или выходит за пределы проекта: {module}"]

    if module in seen_modules:
        errors.append(f"{path.name}: модуль {module} описан более одного раза.")
    seen_modules.add(module)

    try:
        source_tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=module)
    except (OSError, SyntaxError) as error:
        return [*errors, f"{path.name}: не удалось разобрать {module}: {error}"]

    definitions = {
        node.name: node
        for node in source_tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
    }

    api = spec.get("public_api")
    if not isinstance(api, list) or not api:
        return [*errors, f"{path.name}: public_api должен быть непустым списком."]

    for item in api:
        if not isinstance(item, dict):
            errors.append(f"{path.name}: каждый элемент public_api должен быть словарём.")
            continue

        name = item.get("name")
        kind = item.get("kind")
        if not isinstance(name, str) or not isinstance(kind, str) or kind not in {"class", "function"}:
            errors.append(f"{path.name}: у элемента public_api требуются name и kind.")
            continue

        definition = definitions.get(name)
        expected = ast.ClassDef if kind == "class" else (ast.FunctionDef, ast.AsyncFunctionDef)
        if not isinstance(definition, expected):
            errors.append(f"{path.name}: {kind} {name!r} не найден на верхнем уровне {module}.")
            continue

        methods = item.get("methods", [])
        if not isinstance(methods, list) or not all(isinstance(method, str) for method in methods):
            errors.append(f"{path.name}: methods для {name!r} должен быть списком имён.")
            continue
        if kind == "function" and methods:
            errors.append(f"{path.name}: у функции {name!r} не может быть списка methods.")
            continue

        if kind == "class":
            available_methods = {
                node.name
                for node in definition.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            for method in methods:
                if method not in available_methods:
                    errors.append(f"{path.name}: метод {name}.{method} не найден в {module}.")

    return errors


def main() -> int:
    """Validate all module specification files."""
    spec_paths = sorted(SPEC_DIR.glob("*.spec.yaml"))
    if not spec_paths:
        print("Спецификации *.spec.yaml не найдены.")
        return 1

    errors: list[str] = []
    seen_modules: set[str] = set()
    for path in spec_paths:
        errors.extend(validate_spec(path, seen_modules))

    if errors:
        print("\n".join(f"ERROR: {error}" for error in errors))
        return 1

    print(f"Проверено спецификаций: {len(spec_paths)}. Ссылки на модули и символы актуальны.")
    print("Сигнатуры, типы полей и поведение этим валидатором не проверяются.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
