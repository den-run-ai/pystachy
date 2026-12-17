# v0.12.0 stable: regression hunt in the dynamic `Any` areas

Bounded hunt (about one hour) for wrong results or crashes that v0.12.0 introduces
and v0.11.0 does not have. It covers dynamic `Any`, `object` storage, ClassVar callables
(#2082, #2087, #2105) and list/dict subclasses as items (#2057). This research branch is
not for merging.

## Result

Nothing found: 116 probes, no regression from v0.11.0 and no new wrong result.

| Class | Probes | Meaning |
|---|---:|---|
| OK | 54 | CPython, v0.11.0 and v0.12.0 agree |
| FIXED | 3 | v0.11.0 rejects; v0.12.0 matches CPython (`fw_grid`, `fw_del_pop`, `fw_gc_many`, all #2057) |
| SAMEWRONG | 58 | v0.11.0 and v0.12.0 print the same, CPython differs: 49 identical rejections, 9 run-time differences (below) |
| BOTHWRONG | 1 | `ck_self_param`: both reject, with different messages |
| REGRESS, NEWREJECT, NEWWRONG | 0 | |

The 57 probes that match CPython under JIT also match it under AOT (`pystachy build`) and
under JIT with `PYSTACHY_GC_STRESS_PROGRAM=1`, using the rc.2 archive and the local build. Per-probe classes are in
[results.txt](results.txt). [run.sh](run.sh) reruns a set: `run.sh OLD NEW probes/*.py`.

## Compilers

- v0.11.0: release archive `pystachy-v0.11.0-linux-x86_64`, sha256 `636a09bb…`, commit
  6a1ba2fda.
- v0.12.0-rc.2: release archive `pystachy-v0.12.0-rc.2-linux-x86_64`, sha256 `ce49ff5e…`
  (matches SHA256SUMS), commit 8965d0df7. A local build of that commit gave the same classes
  and the same output for all 116 probes; only the file paths in tracebacks differed.
- CPython 3.13.18.

## The nine run-time differences (all in v0.11.0 too)

- Documented deviations: 64-bit `int` overflow (`any_arith`, `tt_bigint`), and
  `str.encode()` through `Any` raising `NotImplementedError` because a `bytes` value
  cannot become `Any` (`any_methods_str`; tests/deviations/dynany_bound_encode_call.py).
- Silent wrong result, not documented (`iadd_list`, `iadd_dict`, `fw_dict`, `fam_iadd`,
  `fam_iadd_dict`, `fam_iadd_dsub`): an augmented assignment to a container item that
  holds a list or dict subclass stores a new plain `list`/`dict`. CPython extends the
  item in place. The subclass and every alias lose the update. Plain list items
  (`iadd_plain`) and subclass locals (`iadd_local`) are correct.

```python
class Stack(list[int]):
    pass


xs = [[1]]
xs.append(Stack([4]))
s = xs[1]
xs[1] += [6]
xs[1] *= 2
print(type(xs[1]).__name__, xs[1] is s, s)
```

CPython 3.13 prints `Stack True [4, 6, 4, 6]`. v0.11.0 and v0.12.0-rc.2 print
`list False [4]`. `d[k] += [...]` and `xs[i] |= {...}` on a dict subclass behave the same way.
A local read back from such a container has the same bug (`u = ys[1]; u += [7]` prints
`Stack False [4]`). It predates v0.12.0, so it does not block v0.12.0 stable. Filed as
[#2110](https://github.com/den-run-ai/pystachy/issues/2110) for the v0.13 alphas.
