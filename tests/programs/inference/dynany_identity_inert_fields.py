# pystachy: dynamic-any
# A marked module's int field read into Any and stored from here (the old identity-inert
# marker is an ordinary comment: #1942).
from typing import Any
import inert_scope

cursor = inert_scope.make("x" * 1000)
a: Any = cursor.pos
number = int("2000")
cursor.pos = number
c: Any = cursor.pos
print(a, c, a == c)
print(getattr(cursor, "pos"), dict(vars(cursor)))
