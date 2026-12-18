"""Stand-in for mypy.report: reports are excluded from this build (#1322)."""

from __future__ import annotations

from mypy.nodes import Expression, MypyFile
from mypy.options import Options
from mypy.types import Type


class Reports:
    def __init__(self, data_dir: str, report_dirs: dict[str, str]) -> None:
        self.data_dir = data_dir
        self.reporters: list[str] = []
        raise NotImplementedError("reports")

    def file(
        self,
        tree: MypyFile,
        modules: dict[str, MypyFile],
        type_map: dict[Expression, Type],
        options: Options,
    ) -> None:
        raise NotImplementedError("reports")

    def finish(self) -> None:
        raise NotImplementedError("reports")
