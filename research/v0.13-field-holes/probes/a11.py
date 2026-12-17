from typing import Any


class Bag:
    def __init__(self) -> None:
        self.xs = []


def put(b: Bag, values: list[Any]) -> None:
    b.xs.append(values)


b = Bag()
values: list[Any] = [1, "two"]
put(b, values)
print(b.xs[0])
