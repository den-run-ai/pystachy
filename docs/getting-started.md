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

Pystachy compiles code that is known before the program runs; `eval()` of a string
is not supported. Change the function to return `eval("0")` when `n` is zero:

```python
def sum_squares(n: int) -> int:
    if n == 0:
        return eval("0")
    total = 0
    for i in range(n):
        total += i * i
    return total


print(sum_squares(10))
```

CPython still prints `285`. `pystachy run squares.py` rejects this program:

```text
squares.py:3: error: unsupported call eval(str)
```

The diagnostic identifies the source file, line and unsupported construct. Return the
value itself instead:

```python
    if n == 0:
        return 0
```

Run the CPython, JIT and AOT commands again; each prints `285`. You can also call
`sum_squares(0)` and check that all three return `0`. See
[unsupported features](language.md#unsupported-features) when a diagnostic names
a construct your program needs.

## Checking a program

`pystachy check FILE.py` checks syntax only. The options below compile the program
and its imports as `ir` does, without LLVM or output. Executing the relevant path
gives stronger evidence than any of them.

| Option | Reports |
|---|---|
| `--semantic` | The first error `run` or `build` would report, then the errors of other statements that do not depend on it. |
| `--strict` | As `--semantic`, and warnings where the compiled program keeps a failure for run time that a strict type checker reports: a use of a value that may be `None`, and a function that can end without returning its value. |
| `--stubs` | As `--semantic`, and a `FILE:LINE: note:` line for each place where the compiled program raises `NotImplementedError` in place of an operation the compiler could not compile. The program's own `raise` statements are not listed. |
| `--json` | The same report as one JSON object on standard output, with nothing on standard error. |
| `--max-errors N` | At most `N` errors (20 by default). |

```console
$ pystachy check two.py --semantic
two.py:2: error: expected str, got int
two.py:6: error: expected int, got str
$ pystachy check two.py --semantic --json
{"version": 1, "complete": true, "diagnostics": [{"file": "two.py", "line": 2, "severity": "error", "message": "expected str, got int"}, {"file": "two.py", "line": 6, "severity": "error", "message": "expected int, got str"}]}
```

Errors appear in the order the compiler finds them: a module's code first, then its
functions. The exit status is 1 when the check reports an error, or a warning of
`--strict`; 2 for a wrong command line; otherwise 0. A `severity` is `error`,
`warning` or `note`.

A compilation stops at its first error. To find another, the check compiles the
program again with the statement that failed left out, and goes on only where
leaving it out cannot change the types that other code reads. It leaves out an
expression statement, a `return` or `raise` in a function whose result is annotated,
and the value of an annotated assignment (`x: int = ...`). It stops at an error in any
other statement; in `__init__` or a function compiled for one call's argument types
(one with an unannotated parameter or result); or in a call that may give an
unannotated empty container its type. It also stops, without reporting the error it
just found, when that error may come of a statement left out: only that statement
compiled a function the program defines, or the code now in error compiled before.
When the check stops before the program compiles, or keeps an error back, a last line
says why, and `"complete"` is `false` with the reason in `"stopped"`:

```console
$ pystachy check bag.py --semantic
bag.py:6: error: unsupported operand type(s) for +: 'int' and 'str'
pystachy check: note: stopped at the last error: its statement calls append() on a container that no annotation there declares: the call may decide its type; other errors may remain
```

`--strict` warns of failures the compiled program keeps for run time, so the program
still compiles. A use of `None` raises there as it does in CPython; a
[missing return](language/compatibility.md#functions-and-object-identity) raises
`RuntimeError` where CPython returns `None`. The warnings cover values of types written
`T | None` for `str`, numbers, tuples and containers. Two kinds of use are not listed. A
value of a class type can hold `None` whether or not its annotation says so. A
module-level variable is not narrowed by a test, so the compiler guards its tested uses
too, and the check skips every statement that reads one. A function that ends in a
`while True:` loop without a `break` is not listed either.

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
