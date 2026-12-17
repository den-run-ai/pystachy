# pystachy: dynamic-any
from typing import Any

state: Any = {"n": 0}
def bump() -> None:
    state["n"] += 1
for _ in range(3):
    bump()
print(state)
counter: Any = 0
def inc() -> None:
    global counter
    counter += 1
inc(); inc()
print(counter)
