# error: typing.Optional is no type argument
# CPython raises TypeError building List[Optional], before it calls value(): a special form without a subscript is no type
from typing import List, Optional, cast


def value() -> int:
    print("called")
    return 1


print(cast(List[Optional], value()))
