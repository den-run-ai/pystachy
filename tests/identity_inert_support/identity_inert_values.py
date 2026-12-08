# pystachy: identity-inert
"""A module that carries the old identity-inert marker, an ordinary comment (#1942)."""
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
