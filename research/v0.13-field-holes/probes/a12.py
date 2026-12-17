from typing import Any


class Box:
    def __init__(self) -> None:
        self.d = {}


def put(b: Box, values: list[Any]) -> None:
    b.d["key"] = values


b = Box()
values: list[Any] = [1, "two"]
put(b, values)
print(b.d["key"])
