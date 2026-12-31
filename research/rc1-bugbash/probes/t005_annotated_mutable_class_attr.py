from typing import ClassVar

class C:
    items: ClassVar[list[int]] = []
    def add(self, x: int) -> None:
        self.items.append(x)

a = C()
a.add(1)
C().add(2)
print(C.items, a.items is C.items)
