# pystachy: dynamic-any
# A module that opts into dynamic Any loads the iterators of builtin containers for a Protocol
# imported under another name (tests/programs/classes/protocol_iter_alias.py)
from typing import Iterator, Protocol as Proto


class Nums(Proto):
    def __iter__(self) -> Iterator[int]: ...


ns: Nums = [5, 6]
print(list(ns))
