# error: a string in a union raises TypeError where typing.cast() builds it
from typing import cast


class A:
    pass


print(cast("A" | None, None))
