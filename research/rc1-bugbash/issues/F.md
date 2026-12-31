## Problem
v0.15.0-rc.1 rejects three small library calls that CPython 3.13 runs; two fail inside the library's own code.

```python
import heapq
import queue
import reprlib
from enum import IntEnum

q = queue.Queue()
q.put(3)
print(reprlib.repr([q.get()]))  # CPython: [3]
print(list(heapq.merge()))  # CPython: []

class Op(IntEnum):
    SUB = 258

print(Op.SUB.to_bytes(2, "big"))  # CPython: b'\x01\x02'
```

- `reprlib.repr()` of a list holding an unannotated queue's item (an `Any` value): [reprlib.py:196](https://github.com/den-run-ai/pystachy/blob/7b0139d8549a99c54e5cd20f753505b5de291c0d/lib/reprlib.py#L196) "cannot infer what _repr_iterable() returns: it calls itself before a return statement does", while compiling `repr_set(set[dyn], int)`. v0.14.0 has no `queue`.
- `heapq.merge()` with no iterables: [heapq.py:450](https://github.com/den-run-ai/pystachy/blob/7b0139d8549a99c54e5cd20f753505b5de291c0d/lib/heapq.py#L450) "cannot iterate over tuple[]". v0.14.0 also fails in `heapq.py`, with another message.
- An `IntEnum` member's `to_bytes()`: "'Op' object has no method 'to_bytes'", in both releases.

## Scope
These three calls, each run alone.

## Done when
Each prints CPython's output with a differential test, or is rejected with an error at the program's own line that names the limit.

Found in an AI-assisted test of v0.15.0-rc.1.
