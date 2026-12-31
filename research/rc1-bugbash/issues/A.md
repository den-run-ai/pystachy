## Problem
v0.15.0-rc.1 prints the right compile error for this program and then a compiler traceback ending in `IndexError: pop from empty list`. The traceback comes from `self.making.pop()` in the `finally` at [expressions.py:1866](https://github.com/den-run-ai/pystachy/blob/7b0139d8549a99c54e5cd20f753505b5de291c0d/src/pystachy_compiler/expressions.py#L1866), which runs while the compile error unwinds and finds the stack already empty.

```python
class Err(Exception):
    def __init__(self, a, b=None):
        super().__init__(a)

for args in [(1,), ("x", 2)]:
    print(Err(*args).args)
```

CPython 3.13 prints `(1,)` and `('x',)`. v0.14.0 prints only `error: parameter 'a' of '__init__' needs a type annotation`, exit status 1. v0.15.0-rc.1 prints that error and then the traceback, exit status 1, under both `run` and `build`.

## Scope
The cleanup of `self.making` in `gen_expr_now` when a compile error unwinds through a list display's item conversion. Compiling this program, an exception class built from a starred tuple, is separate.

## Done when
The program prints the annotation error alone with exit status 1, and an error-case test under `tests/errors/` records that output.

Found in an AI-assisted test of v0.15.0-rc.1.
