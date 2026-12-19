# error: typing.Final[...] is no type argument
# CPython raises TypeError building Union[Final[int], str], before it calls value()
from typing import Final, Union, cast


def value() -> int:
    print("called")
    return 1


print(cast(Union[Final[int], str], value()))
