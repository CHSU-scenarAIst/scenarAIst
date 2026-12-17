"""Общие проверки для pytest-тестов."""


def check(condition: bool, message: str) -> None:
    """Завершить тест с понятным сообщением, если условие ложно."""
    if not condition:
        raise AssertionError(message)
