import mypy.fixup
from mypy.types import AnyType, NoneType, TypeOfAny, UnionType, UninhabitedType, TupleType, get_proper_type
from mypy.options import Options

a = AnyType(TypeOfAny.explicit)
n = NoneType()
u = UnionType([a, n, UninhabitedType()])
print(str(a))
print(str(n))
print(str(u))
print(len(u.items), isinstance(get_proper_type(u), UnionType))
