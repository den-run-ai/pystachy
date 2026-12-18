# error: typing.Annotated[...] takes a type and metadata
# CPython raises TypeError building Annotated[int], before it calls value()
from typing import Annotated, cast


def value() -> int:
    print("called")
    return 1


print(cast(Annotated[int], value()))
