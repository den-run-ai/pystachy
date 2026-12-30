# error: field 'values' redeclared with a different type
# The first other value types a class attribute bound to None (list[int] | None here); a class
# body that binds a value of another type is rejected.
class Base:
    values = None


class A(Base):
    values = [1]


class B(Base):
    values = "x"


print(A.values, B.values)
