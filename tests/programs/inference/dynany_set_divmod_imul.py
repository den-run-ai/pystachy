# pystachy: dynamic-any
# divmod() of two Any sets or frozensets raises CPython's TypeError, rather than giving their
# symmetric difference; and a set's or a frozenset's *= by a str, list or tuple raises the
# unsupported *= of CPython's, which tries no repeat where the left operand has sequence methods
from typing import Any


def attempt(f: Any) -> None:
    try:
        print(f())
    except TypeError as e:
        print("TypeError:", e)


a: Any = {1, 2}
b: Any = {2, 5}
fa: Any = frozenset({1, 2})
attempt(lambda: divmod(a, b))
attempt(lambda: divmod(fa, b))
attempt(lambda: divmod(a, fa))
print(sorted(a ^ b), sorted(a - b), sorted(a | b), sorted(a & b))
for seq in ["ab", [1], (2,)]:
    s: Any = {3}
    f: Any = frozenset({4})
    try:
        s *= seq
    except TypeError as e:
        print("TypeError:", e)
    try:
        f *= seq
    except TypeError as e:
        print("TypeError:", e)
    print(s, f)
n: Any = 2
seq2: Any = [7]
n *= seq2
print(n)
d: Any = {"k": 1}
try:
    d *= seq2
except TypeError as e:
    print("TypeError:", e)
