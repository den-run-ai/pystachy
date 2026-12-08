# In a module that does not opt in to dynamic Any, of a program whose other module does, type()
# of an itertools iterator, typed or an Any value's, is the type CPython gives it, not generator's
from itertools import chain, islice

from standin_box import box


def g():
    yield "a"


it = islice("abc", 2)
print(type(it).__name__, type(it).__module__)
print(type(it) is type(chain("a")), type(it) is type(islice("b", 1)), type(it) is type(g()), type(it) is list)
a = box(chain("x"))
print(type(a) is type(it), type(a) is type(chain("y")), type(a) is type(g()))
print(type(a).__name__)
print(list(it))
