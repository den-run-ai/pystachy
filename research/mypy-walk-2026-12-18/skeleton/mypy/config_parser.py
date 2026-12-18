"""Stand-in for mypy.config_parser: configuration files and inline '# mypy:' comments are excluded from this build."""

from __future__ import annotations

from mypy.options import Options


def parse_mypy_comments(
    args: list[tuple[int, str]], template: Options
) -> tuple[dict[str, object], list[tuple[int, str]]]:
    raise NotImplementedError("inline '# mypy:' configuration comments")


def get_config_module_names(filename: str | None, modules: list[str]) -> str:
    if not filename or not modules:
        return ""
    return ", ".join(f"[mypy-{module}]" for module in modules)
