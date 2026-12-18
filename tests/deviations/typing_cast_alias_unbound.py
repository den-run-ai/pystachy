# Documented deviation: typing.cast() reads the type alias, NewType or type variable that its
# first argument names without checking that its statement, or the import that binds it here,
# has run. CPython builds the argument when the call runs and raises NameError: name 'Pos' is
# not defined. A class is checked, as isinstance() checks it.
from typing import cast


def early(x: int) -> int:
    return cast(Pos, x)


try:
    print(early(1))
except NameError as e:
    print("NameError", e)
Pos = int
print(early(2))
