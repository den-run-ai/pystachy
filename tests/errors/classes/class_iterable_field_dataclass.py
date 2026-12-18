# error: class_iterable_field_dataclass.py:10: error: unsupported type annotation
# A dataclass's Iterable field stays unsupported: only a class with an __init__ of its own, or
# none, holds one as a stored interface (#1404).
from dataclasses import dataclass
from typing import Iterable


@dataclass
class Row:
    cells: Iterable[int]


r = Row([1, 2])
print(list(r.cells))
