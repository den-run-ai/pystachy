# error: dict[str,int] does not implement P.__contains__() here: the builtin method cannot take every object for 'other'
from typing import Protocol


class P(Protocol):
    def __contains__(self, other: object) -> bool: ...


p: P = {"a": 1}
print(2 in p)  # CPython prints False. Converting the key to str raises.
