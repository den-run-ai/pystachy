# error: types_generic_alias_inherited_subscript.py:14: error: subscripting class 'Sub' at run time is not supported: CPython makes Sub[...] a types.GenericAlias (its __class_getitem__ = classmethod(GenericAlias)), and Pystachy has no generic aliases
# A subclass inherits the idiom for a generic class, so its subscripts at run time are an error too
from types import GenericAlias


class Base:
    __class_getitem__ = classmethod(GenericAlias)


class Sub(Base):
    pass


print(Sub[int])
