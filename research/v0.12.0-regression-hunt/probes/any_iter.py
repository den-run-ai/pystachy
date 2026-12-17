# pystachy: dynamic-any
from typing import Any

def g(n: int) -> Any:
    for i in range(n):
        yield i * i
x: Any = g(4)
print(next(x), list(x))
it: Any = iter([1, 2, 3])
print(next(it), next(it), next(it, "done"), next(it, "done"))
print(list(zip([1, 2], "ab")), list(enumerate("xy", 1)), list(map(str, [1, 2])), list(filter(None, [0, 1, 2])))
z: Any = {"k": 1, "j": 2}
print([k for k in z], [v for v in z.values()], sum(z.values()), min(z), max(z, key=lambda k: z[k]))
