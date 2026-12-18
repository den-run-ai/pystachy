# Type aliases of Iterable that other modules' class bodies name (#1404).
from collections.abc import Iterable
from typing import Iterable as It

Ints = Iterable[int]
Strs = It[str]
