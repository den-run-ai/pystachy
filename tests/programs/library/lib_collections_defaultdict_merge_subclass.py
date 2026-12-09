# A defaultdict takes a subclass's items through its __iter__, keys() and __getitem__, which it
# overrides, as CPython's dict_merge does for a subclass with its own __iter__: update() and |=
from collections import defaultdict
from typing import Iterator


class Shown(defaultdict[str, int]):
    def __iter__(self) -> Iterator[str]:
        return iter(["visible"])

    def keys(self) -> list[str]:  # type: ignore[override]
        return ["visible"]

    def __getitem__(self, key: str) -> int:
        return 99


def run() -> None:
    a = Shown(int)
    a["stored"] = 1
    d1: defaultdict[str, int] = defaultdict(int)
    d1.update(a)
    print("update", sorted(d1.items()))
    d2: defaultdict[str, int] = defaultdict(int)
    d2 |= a
    print("|=", sorted(d2.items()))


run()
