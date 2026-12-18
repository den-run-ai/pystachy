# error: typing.ClassVar[...] is no type argument
# CPython raises TypeError building List[CV], before it calls value(): the alias holds ClassVar[int]
from typing import ClassVar, List, cast

CV = ClassVar[int]


def value() -> int:
    print("called")
    return 1


print(cast(List[CV], value()))
