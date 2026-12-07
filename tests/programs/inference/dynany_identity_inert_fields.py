# pystachy: dynamic-any
# A hinted module's int field read into Any and stored from here. Whether two such reads are
# one object is a documented deviation: tests/deviations/dynany_identity_inert_value.py.
from typing import Any
import inert_scope

cursor = inert_scope.make("x" * 1000)
a: Any = cursor.pos
number = int("2000")
cursor.pos = number
c: Any = cursor.pos
print(a, c, a == c)
print(getattr(cursor, "pos"), dict(vars(cursor)))
