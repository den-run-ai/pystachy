# pystachy: dynamic-any
# Fractions in dynamic Any storage: text, equality and hashing with numbers of other types, and
# Fraction() of an Any value (an operator's Any operand is rejected: see
# tests/errors/library/lib_fractions_any_operand.py).
from typing import Any
from fractions import Fraction

vals: list[Any] = [Fraction(1, 2), 3, 2.5, Fraction(-7, 3)]
print([str(v) for v in vals], [repr(v) for v in vals], vals[0] == Fraction(2, 4), vals[1] == Fraction(3))
d: dict[Any, Any] = {Fraction(1, 2): "half", 0.5: "float", Fraction(3): "three", 3: "int"}
print(d, d[Fraction(6, 2)], hash(vals[0]) == hash(0.5))
total = Fraction(0)
for v in vals:
    if isinstance(v, (Fraction, int)):
        total = total + Fraction(v)
print(total, Fraction(vals[1]), Fraction(vals[0]), Fraction("3/9"))
