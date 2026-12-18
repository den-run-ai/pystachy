# typing.cast() targets whose unions and type arguments name typing's own types, a NewType and a
# type variable, each of which CPython builds. from __future__ import annotations changes
# nothing for a call's argument: the names are bound because the module imports them.
from __future__ import annotations

import collections.abc
import typing
from typing import Any, Callable, Hashable, List, NewType, Optional, Sized, TypeVar, Union, cast

T = TypeVar("T")
Count = NewType("Count", int)


def value(n: int) -> int:
    print("value", n)
    return n


print(cast(Hashable | Sized, value(1)))
print(cast(Count | int, value(2)), cast(Optional[Count], value(3)))
print(cast(TypeVar | int, value(4)), cast(List[T], [value(5)]))
print(cast(Any | None, value(6)), cast(typing.Any | int, value(7)))
print(cast(Union[Callable[..., Any], None], value(8)))
print(cast(typing.List[typing.Optional[int]], [value(9)]))
print(cast(collections.abc.Callable[[int], Any] | None, value(10)), cast(collections.abc.Sequence | None, value(11)))
