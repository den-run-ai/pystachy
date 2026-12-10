# Your first compiled program

Pystachy is useful for CPU work expressed as typed Python loops, functions and
containers. Start with a small part of your application whose output you can
check with CPython. The [language](language.md#support-at-a-glance) and
[library](stdlib.md#library-support-at-a-glance) references describe the supported subset;
arbitrary Python packages may require adaptation or the explicit
[CPython bridge](ffi.md#calling-cpython-libpyobjpy).

## Install and run

Follow [installation](install.md) for a native archive, Docker or a source build.
After installation, save this as `squares.py`:

```python
def sum_squares(n: int) -> int:
    total = 0
    for i in range(n):
        total += i * i
    return total


print(sum_squares(10))
```

Run the same source three ways:

```sh
python3 squares.py
pystachy run squares.py
pystachy build squares.py -o squares
./squares
```

Each execution prints `285`. `run` compiles and executes the program with JIT;
`build` produces a native executable you can run again without compiling. This
example does not need Python at runtime once built. `pystachy --help` lists every
command; settings such as the optimization level are
[environment variables](internals.md#environment-variables), not options.

From a source checkout, use `./pystachy` after `make`, or replace `pystachy` with
`python3 -m pystachy` to use the hosted compiler before bootstrapping.

## Try an unsupported construct

Sequence, class and literal `match` patterns are supported. A mapping pattern still
needs an ordinary conditional. Insert this unsupported mapping pattern after the
definition:

```python
def sum_squares(n: int) -> int:
    match {"n": n}:
        case {"n": 0}:
            return 0
    total = 0
    for i in range(n):
        total += i * i
    return total


print(sum_squares(10))
```

CPython still prints `285`. `pystachy run squares.py` rejects this program:

```text
squares.py:3: error: mapping patterns are not supported
```

The diagnostic identifies the source file, line and unsupported construct. Replace
the three-line `match` block with a supported conditional:

```python
    if n == 0:
        return 0
```

Run the CPython, JIT and AOT commands again; each prints `285`. You can also call
`sum_squares(0)` and check that all three return `0`. See
[unsupported features](language.md#unsupported-features) when a diagnostic names
a construct your program needs. `pystachy check` checks syntax only.
`pystachy check FILE.py --semantic` also compiles the program and its imports as
`ir` does, without LLVM or output, and reports the first error `run` or `build`
would. Executing the relevant path gives stronger evidence.
`pystachy check FILE.py --stubs` compiles the same way and lists each place where
the compiled program raises `NotImplementedError` in place of an operation the
compiler could not compile, as `FILE:LINE: note:` lines; the program's own `raise`
statements are not listed.

## Check staged files with pre-commit

With [pre-commit](https://pre-commit.com/) installed and Python 3.11+ available as
`python3`, add this hook to your project's `.pre-commit-config.yaml`. Replace
`TAG_OR_COMMIT` with a Pystachy tag or full commit that contains the hook.

```yaml
repos:
  - repo: https://github.com/den-run-ai/pystachy
    rev: TAG_OR_COMMIT
    hooks:
      - id: pystachy-check
```

Run `pre-commit install` to check staged Python files on each commit, or
`pre-commit run pystachy-check --all-files` to check all tracked Python files.
The hook runs the selected revision's `check` command once per file. It reports
syntax errors without executing your code or installing LLVM. It also rejects valid
source that Pystachy cannot read yet, such as `\N{...}` escapes, non-ASCII
identifiers and encodings other than UTF-8, Latin-1 and ASCII
([source text limits](language/compatibility.md#source-text)).
Use the hook's `exclude` pattern for files that Pystachy will not compile.

## Measure the work you care about

This ten-element example is too small to demonstrate a useful speedup. Start with
correctness and a representative input, then separate these costs:

| Command or region | What you measure |
|---|---|
| `pystachy build squares.py -o squares` | AOT compilation |
| `./squares` | Executable startup and program execution |
| `pystachy run squares.py` | Cache validation or JIT compilation, then execution |
| `PYSTACHY_PROGRAM_CACHE=0 pystachy run squares.py` | JIT compilation, startup and execution on every invocation |
| A timer around repeated calls inside the program | Steady work after startup, excluding compilation |

The Linux native CLI uses a [program cache](program-cache.md) by default. Report
first fills, validated hits and uncached launches separately. Set
`PYSTACHY_PROGRAM_CACHE=0` when measuring repeated compilation, and warm the
separate runtime cache first. Repeat measurements, compare medians, and check outputs in
every mode. Ordinary integers are checked signed 64-bit values: increasing the
input enough to overflow is a correctness change, not a useful timing sample.

Use [performance](performance.md) for reproducible comparisons and LLVM inspection,
or a complete application such as the [event router](../examples/route/README.md).
To see where a program is analyzed, optimized and lowered, follow the
[compiler pipeline](internals.md#compilation-pipeline).
