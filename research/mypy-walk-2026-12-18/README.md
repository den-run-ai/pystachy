# mypy walking skeleton, 2026-12-18

Raw evidence for [#1322](https://github.com/den-run-ai/pystachy/issues/1322): mypy 2.4.1's
sources, edited one stand-in at a time until small drivers compile with Pystachy. It is a
record of what Pystachy rejects in mypy, not a port, and it is not for merging.

Three drivers that build types, expand them and report errors compile, run and print what
CPython prints. The driver that type-checks one assignment through `mypy.build.build()`
does not compile, and neither does the parser-only driver. The
[result on #1322](https://github.com/den-run-ai/pystachy/issues/1322#issuecomment-7839931058)
gives the survey behind the estimate of 230 to 530 stand-ins for that one-assignment target.

## Contents

| Path | What it holds |
|---|---|
| `LICENSE-mypy` | mypy's license, from the source archive. typeshed's is `skeleton/mypy/typeshed/LICENSE` |
| `skeleton/mypy/` | mypy 2.4.1 with the stand-ins applied |
| `skeleton/standins/` | `socket`, `configparser`, `ast`, `pathspec` and `site` modules that raise when used |
| `skeleton/drv_*.py` | the drivers |
| `skeleton/expected_check.txt` | what CPython prints for `drv_check.py` on this tree |
| `skeleton/patch.py`, `stub.py`, `align.py` | the helpers that made each edit and its commit |

The first commit under this directory holds the upstream sources unmodified: `mypy/` from
the PyPI source archive `mypy-2.4.1.tar.gz` (SHA-256
`63b590965691e540a335fa74dadf31a7069142f6b72e234689bbd244edf55623`), without `mypy/test/`,
`mypy/xml/`, `mypy/py.typed` and `mypyc/`, which no driver reads. Each later commit is one
edit, and its subject names the kind of stand-in and the site, for example
`library: os.path.splitdrive :: mypy/fscache.py:163`. A subject with `[stubbed: f, C.m]`
replaced those function bodies with `raise NotImplementedError(...)`.

```sh
first=$(git log --reverse --format=%H -- research/mypy-walk-2026-12-18 | head -1)
git log --oneline $first..HEAD -- research/mypy-walk-2026-12-18          # the stand-ins
git diff $first HEAD -- research/mypy-walk-2026-12-18/skeleton/mypy      # their sum
```

Their sum is 331 changed regions (`git diff -U0`) in 37 files: 519 lines added and 3,169
removed. Most removed lines are whole features left out, in `report.py`, `config_parser.py`
and `build.py`: reports, configuration files, cache metadata, the daemon's fine-grained
dependencies, parallel workers, the SQLite store and t-strings. The tree has 57 more
`raise NotImplementedError` lines than upstream.

## Results

Measured on 2026-12-18, x86-64 Linux, LLVM 18, CPython 3.13.18, with `pystachy run` (JIT)
and `PYSTACHY_DYNAMIC_ANY_FALLBACK=1`. "Matches" means exit status 0 and the same standard
output as CPython on the same tree. AOT and ARM were not measured.

| Driver | What it does | Combined compiler | v0.13.0-rc.2 (`5bb4e61e`) |
|---|---|---|---|
| `drv_etv.py` | constructs an `ExpandTypeVisitor` | matches | matches |
| `drv_types.py` | builds and prints `Any`, `None` and a union | matches | rejected at `type_visitor.py:406` |
| `drv_err2.py` | reports an error through `Errors` | matches | rejected: `ErrorInfo` is a class template |
| `drv_parse2.py` | parses a source text to mypy's tree | rejected at `nativeparse.py:343` | rejected: `ErrorInfo` |
| `drv_check.py` | `mypy.build.build()` of `x: int = 1` and `x: int = "a"` | rejected at `modulefinder.py:491` | rejected at `build.py:4642` |

The combined compiler is a local merge that was not published: v0.13.0-alpha.2 main
(`61028014`) with pull requests #2157, #2158, #2162, #2171, #2181, #2184, #2194 and #2210,
which have since merged, and #2159, #2165, #2182, #2214, #2216 and #2224, which are open.
It lacks #2222, #2226 and #2227, whose stand-ins are still in the tree. The `ErrorInfo`
rejection on the released compiler is the one #2182 removes.

The first rejections that remain on the combined compiler:

- `modulefinder.py:491`: a return annotation whose union mixes class references with
  containers.
- `nativeparse.py:343`: values read from a heterogeneous dict into a tuple. Before the
  parser, `mypy/strconv.py` (the tree printer) puts nodes and typed lists into `list[Any]`
  displays; `drv_parse2.py` avoids it.

## Reproduce

CPython needs mypy's requirements (`typing_extensions`, `mypy_extensions`, `librt`,
`pathspec`). Run from `skeleton/`, so that this `mypy/` is the one imported:

```sh
cd research/mypy-walk-2026-12-18/skeleton
python3.13 drv_types.py
env PYSTACHY_PATH=$PWD:$PWD/standins PYSTACHY_DYNAMIC_ANY_FALLBACK=1 pystachy run drv_types.py
```

## Limits

A stand-in changes the program: where the tree runs, it runs a reduced mypy. The matching
drivers exercise type construction, type expansion and error reporting only. Nothing of the
semantic analyser or the checker has run natively, and the bodies of `semanal.py` and
`checker.py` are almost unsurveyed.
