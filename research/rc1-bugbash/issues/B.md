## Problem
v0.15.0-rc.1 rejects four coroutine shapes whose `def` twins compile, with misleading messages. CPython 3.13 runs them; v0.14.0 rejects asyncio.

```python
import asyncio
from typing import Protocol

class Count:
    def __init__(self, n: int) -> None:
        self.n = n
    def __aiter__(self):
        return self
    async def __anext__(self) -> int:
        if self.n <= 0:
            raise StopAsyncIteration
        self.n -= 1
        return self.n

async def maybe(n: int):
    if n > 0:
        return n
    return None

async def add(a: int, b: int) -> int:
    return a + b

class Source(Protocol):
    async def read(self) -> str: ...
```

Run alone, each use fails:
- `[v async for v in Count(3)]`: "received an object from __aiter__ that does not implement __anext__: NoneType"; `-> "Count"` fixes it.
- `asyncio.run(maybe(2))`: "maybe() returns int and ends without a value elsewhere".
- `asyncio.run(add(*[1, 2]))`, also `*map(int, "34")`: "unpacking a list[int] into the arguments of __main__.add() is not supported".
- `Source` as a parameter type: "unsupported decorator @async on read".

## Scope
These four shapes in `async def`.

## Done when
Each compiles and prints CPython's output as its `def` twin does, or gets a message naming the real limit, with a test for each.

Found in an AI-assisted test of v0.15.0-rc.1.
