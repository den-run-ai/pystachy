# error: 'Hook' object has no method '__hash__'
# CPython finds object.__hash__ before __getattr__. Never call the hook.
from typing import Callable, Protocol


class P(Protocol):
    def __hash__(self) -> int: ...


def fake() -> int:
    return 17


class Hook:
    def __getattr__(self, name: str) -> Callable[[], int]:
        print("hook", name)
        return fake


def check(p: P) -> None:
    print(p.__hash__() == hash(p))


check(Hook())
