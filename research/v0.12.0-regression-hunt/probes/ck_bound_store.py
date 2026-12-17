from typing import Callable, ClassVar


class Acc:
    def __init__(self) -> None:
        self.total = 0

    def add(self, v: int) -> int:
        self.total += v
        return self.total


class Hook:
    fire: ClassVar[Callable[[int], int]] = abs


a = Acc()
Hook.fire = a.add
h = Hook()
print(h.fire(2), h.fire(3), Hook.fire(5), a.total)
