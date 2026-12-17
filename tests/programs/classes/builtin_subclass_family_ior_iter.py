# m |= m where m is a union of a dict and an object of a class deriving from dict that defines
# __iter__: dict.update would iterate the object's keys(), so the union's arms take it


from typing import Iterator


class Odd(dict[str, int]):
    def __iter__(self) -> Iterator[str]:
        return iter(sorted(dict.keys(self)))


ms: list[dict[str, int]] = []
ms.append({"a": 1})
ms.append(Odd({"b": 2, "c": 3}))
for m in ms:
    m |= m
    print(len(m), sorted(m.items()))
