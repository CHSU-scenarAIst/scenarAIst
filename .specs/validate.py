"""Validate references in the code-derived module specifications."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = Path(__file__).resolve().parent


def load_spec(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load one YAML specification."""
    try:
        spec: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        return None, f"{path.name}: не удалось прочитать YAML: {error}"
    if not isinstance(spec, dict):
        return None, f"{path.name}: корень спецификации должен быть YAML-словарём."
    return spec, None


def load_definitions(
    path: Path,
    module: str,
    seen_modules: set[str],
) -> tuple[dict[str, ast.AST] | None, list[str]]:
    """Parse a source module and return its top-level class/function definitions."""
    source_path = (ROOT / module).resolve()
    if not source_path.is_relative_to(ROOT) or not source_path.is_file():
        return None, [f"{path.name}: исходный модуль не найден или выходит за пределы проекта: {module}"]

    errors: list[str] = []
    if module in seen_modules:
        errors.append(f"{path.name}: модуль {module} описан более одного раза.")
    seen_modules.add(module)

    try:
        source_tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=module)
    except (OSError, SyntaxError) as error:
        return None, [*errors, f"{path.name}: не удалось разобрать {module}: {error}"]

    definitions = {
        node.name: node
        for node in source_tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
    }
    return definitions, errors


def validate_class_methods(
    path: Path,
    name: str,
    methods: list[str],
    definition: ast.AST,
) -> list[str]:
    """Validate methods on a documented class."""
    if not isinstance(definition, ast.ClassDef):
        return [f"{path.name}: class {name!r} не найден на верхнем уровне исходного модуля."]

    available_methods = {
        node.name for node in definition.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    return [
        f"{path.name}: метод {name}.{method} не найден в исходном модуле."
        for method in methods
        if method not in available_methods
    ]


def validate_function_definition(
    path: Path,
    name: str,
    methods: list[str],
    definition: ast.AST,
) -> list[str]:
    """Validate a documented module-level function."""
    if not isinstance(definition, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return [f"{path.name}: function {name!r} не найден на верхнем уровне исходного модуля."]
    return [f"{path.name}: у функции {name!r} не может быть списка methods."] if methods else []


def validate_api_item(path: Path, item: Any, definitions: dict[str, ast.AST]) -> list[str]:
    """Check one public API declaration against the parsed source module."""
    if not isinstance(item, dict):
        return [f"{path.name}: каждый элемент public_api должен быть словарём."]

    name = item.get("name")
    kind = item.get("kind")
    if not isinstance(name, str) or not isinstance(kind, str) or kind not in {"class", "function"}:
        return [f"{path.name}: у элемента public_api требуются name и kind."]

    definition = definitions.get(name)
    if definition is None:
        return [f"{path.name}: {kind} {name!r} не найден на верхнем уровне исходного модуля."]

    methods = item.get("methods", [])
    if not isinstance(methods, list) or not all(isinstance(method, str) for method in methods):
        return [f"{path.name}: methods для {name!r} должен быть списком имён."]

    if kind == "class":
        return validate_class_methods(path, name, methods, definition)
    return validate_function_definition(path, name, methods, definition)


def validate_public_api(
    path: Path,
    api: Any,
    definitions: dict[str, ast.AST],
) -> list[str]:
    """Validate all public API declarations in a specification."""
    if not isinstance(api, list) or not api:
        return [f"{path.name}: public_api должен быть непустым списком."]
    errors: list[str] = []
    for item in api:
        errors.extend(validate_api_item(path, item, definitions))
    return errors


def validate_spec(path: Path, seen_modules: set[str]) -> list[str]:
    """Check YAML structure and that documented symbols exist in the source module."""
    spec, error = load_spec(path)
    if error is not None:
        return [error]
    if spec is None:
        return []

    module = spec.get("module")
    if not isinstance(module, str) or not module:
        return [f"{path.name}: требуется строковое поле module."]

    definitions, errors = load_definitions(path, module, seen_modules)
    if definitions is None:
        return errors
    return [*errors, *validate_public_api(path, spec.get("public_api"), definitions)]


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
