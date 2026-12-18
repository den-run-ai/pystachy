# error: typing.overload is no type
# CPython raises TypeError building typing.overload | None, before it calls value()
import typing
from typing import cast


def value() -> int:
    print("called")
    return 1


print(cast(typing.overload | None, value()))
