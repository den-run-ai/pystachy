# pystachy: dynamic-any
# isinstance() of a tuple of classes held as an Any value raises NotImplementedError, where
# CPython tests each class; the tuple itself, written as isinstance()'s argument, is supported
from typing import Any

kinds: Any = (int, str)
print(isinstance(3, (int, str)))
try:
    print(isinstance(3, kinds))
except NotImplementedError as e:
    print("NotImplementedError:", e)
