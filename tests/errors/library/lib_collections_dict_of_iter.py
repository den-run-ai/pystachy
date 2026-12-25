# error: dict() of an object ('Counter') is not supported: make the dict with a comprehension ({k: v for k, v in x.items()})
# CPython copies a dict by the items it holds, but one whose class defines __iter__ by its
# keys() and __getitem__: which of the two an object of a class derived from Counter takes is
# its own class's to say, so no dict(c) of a Counter compiles in a program with such a class
# (tests/programs/library/lib_collections_dict_of_stored.py has the classes that define none)
from collections import Counter
from typing import Iterator


def copy_of(c: Counter[str]) -> dict[str, int]:
    return dict(c)


class Walk(Counter[str]):
    def __iter__(self) -> Iterator[str]:
        return iter(["w"])

    def __getitem__(self, k: str) -> int:
        return 9


print(copy_of(Walk(["a"])))
