import os.path
from typing import Callable


class H:
    f: Callable[[str], str] = os.path.basename


a = H()
b = H()
b.f = os.path.basename
print(a.f("a/b"), b.f("a/b"), H.f("a/b"))
