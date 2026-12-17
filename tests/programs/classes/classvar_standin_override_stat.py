# a stand-in for a C function overriding another in a subclass stays unbound in both (#2117)
import stat
from typing import Callable, ClassVar


class Mode:
    test: ClassVar[Callable[[int], bool]] = stat.S_ISREG


class DirMode(Mode):
    test: ClassVar[Callable[[int], bool]] = stat.S_ISDIR


for m in [Mode(), DirMode()]:
    print(type(m).__name__, m.test(0o040755), m.test(0o100644))
