## Problem
In v0.14.0 and v0.15.0-rc.1, a file opened in text mode has no `seek()` or `tell()` (`error: 'file' has no method 'tell'`), while binary-mode files have both. That also stops `tempfile.NamedTemporaryFile("w+")`, new in v0.15, whose wrapper fails inside [_pystachy_tempfile.py:187](https://github.com/den-run-ai/pystachy/blob/7b0139d8549a99c54e5cd20f753505b5de291c0d/lib/_pystachy_tempfile.py#L187) with `'file' has no method 'seek'`.

```python
import tempfile

with tempfile.NamedTemporaryFile("w+") as f:
    f.write("hello")
    f.seek(0)
    print(f.read(), f.tell())
```

CPython 3.13 prints `hello 5`. v0.14.0 rejects `NamedTemporaryFile(str)`. `open(p, "w+")` followed by `tell()` or `seek(0)` fails at compile time in both releases.

## Scope
`seek()` and `tell()` on text-mode files from `open()` and `tempfile`, with CPython's text-mode limits: `seek()` takes 0 or a `tell()` result, and a nonzero relative seek raises `io.UnsupportedOperation`.

## Done when
The program prints CPython's output, and differential tests cover `open(p, "w+")` with `tell()` and `seek(0)` and the `NamedTemporaryFile("w+")` round trip.

Found in an AI-assisted test of v0.15.0-rc.1.
