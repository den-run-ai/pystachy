## Problem
v0.15.0-rc.1 rejects these programs, which CPython 3.13 runs, with messages that name the wrong cause. v0.14.0 prints the same messages, but rejects `n *= 3` too.

```python
class V:
    n = 1
    n *= 3
    s = "a"
    s *= 2

class E(Exception):
    pass

e = E("a")
e.args = ("b",)
print(bool.from_bytes(b"\x01", "big"))
```

Each part, run alone, fails:
- `s *= 2`: "a class body may only contain fields, methods, a docstring, pass and ..., not an augassign statement", yet `n *= 3` compiles.
- `e.args = ("b",)`: "BaseException's attribute args is not supported (str(e) and repr(e) are)"; v0.15 reads `e.args`, and a builtin class gets an accurate message.
- `bool.from_bytes`: "'fn[b:bool]' has no method 'from_bytes'".
- Import cycle (`main.py`: `import sa`; `sa.py`: `EARLY = "early"`, `from sb import *`, `RESULT = seen`; `sb.py`: `from sa import *`, `seen = sorted(k for k in dir() if k.isupper())`): `sb.py:1` gets "'RESULT' of module sa is read here", but the star import does not read the unbound `RESULT`. CPython prints `['EARLY']`.

## Scope
These four messages.

## Done when
Each error names the unsupported construct, with an error-case test for each.

Found in an AI-assisted test of v0.15.0-rc.1.
