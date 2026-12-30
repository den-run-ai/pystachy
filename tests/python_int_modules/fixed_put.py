# A module that does not opt in: its int parameters take 64-bit values.
def put(i: int, x: list[int]) -> str:
    return f"{i} {x}"


def put_opt(i: int, x: list[int] | None) -> str:
    return f"{i} {x}"


def put_tag(i: int, x: list[int], tag: str = "t") -> str:
    return f"{i} {x} {tag}"


def add(a: int, b: int) -> int:
    return a + b
