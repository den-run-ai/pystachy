# error: dict() of an object ('Pairs') is not supported: make the dict with a comprehension ({k: v for k, v in x.items()})
# CPython's dict(x) of an object without keys() takes the pairs it iterates over; a mapping
# object, with keys() and __getitem__, is copied (tests/programs/library/lib_collections_dict_of.py)
from typing import Iterator


class Pairs:
    def __iter__(self) -> Iterator[tuple[str, int]]:
        return iter([("a", 1)])


print(dict(Pairs()))
