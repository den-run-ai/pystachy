# typing.cast() builds its first argument before it reads the value: each of these subscripts
# of typing's names is one that CPython builds without an error, so the value is read and
# returned (those that raise TypeError there are rejected: tests/errors/inference/typing_cast_*)
from typing import Annotated, Any, Callable, ClassVar, Dict, Final, List, Literal, Optional, Sequence, Tuple, Type, Union, cast
import typing


class C:
    pass


COUNT = [0]


def value() -> int:
    COUNT[0] += 1
    return COUNT[0]


print(cast(Final[int], value()), cast(ClassVar[int], value()), cast(Final["C"], value()))
print(cast(Union[int, str], value()), cast(Union[int], value()), cast(Union[int, None, "C"], value()), cast(typing.Union[int, str], value()))
print(cast(Tuple[()], value()), cast(Tuple[int, ...], value()), cast(Tuple[int, str, C], value()), cast(Tuple[...], value()))
print(cast(Callable[..., int], value()), cast(Callable[[int, str], Any], value()), cast(Callable[[], None], value()), cast(Callable[[Optional], int], value()))
print(cast(Annotated[int, "m", 3, None], value()), cast(Annotated[List[int], "m"], value()))
print(cast(Optional["C"], value()), cast(List[Optional[int]], value()), cast(Dict[str, List[int]], value()), cast(Type[C], value()), cast(Sequence[Any], value()))
print(cast(List[Literal[1, "a"]], value()), cast(List[List], value()), cast(List[...], value()), cast(Optional[Callable[..., Any]], value()))
print(cast(List[int] | None, value()), cast(int | Tuple[int, ...], value()), cast(Any | int, value()), cast(list[Final], value()), cast(Final, value()), cast(Optional, value()))
print(COUNT[0])
