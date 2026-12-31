from dataclasses import dataclass
from typing import ClassVar

@dataclass
class Pt:
    dims: ClassVar[int] = 2
    x: int = 0
    y: int = 0

p = Pt(1)
Pt.dims = 3
print(p, p.dims, Pt.dims)
