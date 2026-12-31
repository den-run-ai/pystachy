## Problem
v0.15.0-rc.1 rejects `print()` of a starred generator whose items are not `str` with `error: sequence item 0: expected str instance, int found`, a `str.join()` message that names no cause in the program. v0.14.0 said `unpacking a Generator[int] into the arguments of print() is not supported`. A generator function fails the same way, with or without `sep=`.

```python
def g():
    yield 1
    yield 2

print(*(x * x for x in range(4)), sep=",")
print(*g())
```

CPython 3.13 prints `0,1,4,9` and `1 2`. v0.15.0-rc.1 already compiles `print(*map(abs, [-1, 2]))` and `print(*(str(x) for x in range(3)))`.

## Scope
`print()` with a starred generator expression or generator function whose items are not `str`, with or without `sep=` and `end=`.

## Done when
Both lines print CPython's output, as `print(*map(...))` does, with a differential test; or the compile error again names the starred generator, with an error-case test.

Found in an AI-assisted test of v0.15.0-rc.1.
