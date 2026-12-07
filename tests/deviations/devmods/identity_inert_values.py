# pystachy: identity-inert
"""A module whose numbers are values: its boundary keeps no number's identity."""
LIMIT = 1000
RATE = float("nan")


class Cursor:
    def __init__(self, text: str) -> None:
        self.pos = len(text)
        self.mark: int | None = None

    def seek(self, pos: int) -> int:
        self.pos = pos
        return self.pos


def same(x: float) -> float:
    return x


def mixed(x: int | str) -> int | str:
    return x
