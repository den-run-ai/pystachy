# typing.Protocol through an alias of the module declares an interface whose table iterates a
# builtin container (alone in its program, as tests/programs/classes/protocol_iter_alias.py)
import typing as t
from collections.abc import Iterator as It


class Nums(t.Protocol):
    def __iter__(self) -> It[int]: ...


ns: Nums = (3, 4)
print(list(ns), sum(ns))
