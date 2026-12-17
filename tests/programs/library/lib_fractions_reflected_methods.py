# Fraction's reflected fallback calls a method of the other operand's class, inherited or beside a
# __getattr__(), as CPython does after Fraction declines, and raises TypeError for a class with
# none (a field or __getattr__() alone is a compile error: the lib_fractions_*_reflected errors).
from fractions import Fraction


class Base:
    def __radd__(self, v: Fraction) -> str:
        return f"Base.__radd__({v})"


class Derived(Base):
    pass


class Hooked:
    def __getattr__(self, name: str) -> int:
        raise AttributeError(name)

    def __rmul__(self, v: Fraction) -> str:
        return f"Hooked.__rmul__({v})"


class Plain:
    pass


print(Fraction(1, 2) + Derived())
print(Fraction(2, 3) * Hooked())
try:
    print(Fraction(1, 2) + Plain())
except TypeError as e:
    print("TypeError", e)
