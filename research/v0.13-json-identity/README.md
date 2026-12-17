# #2141 identity-liveness review (a4e06ab10)

Probes for #2141 (json_loads identity liveness, #2115). Each `.py` has CPython 3.13's output
and exit status in its `.cpy`. `runprobes.sh` runs each with the PR's compiler (JIT, AOT, JIT under
`PYSTACHY_GC_STRESS_PROGRAM=1`) and with v0.12.0, and prints ok/DIFF against CPython.

- j01-j19: identity of copies, moves and lazy field locals across control flow.
- k01-k19: reductions of gpt-6.3-astra's review (`astra-gpt-6.3.md`). k03-k08 and k17 are rejected
  at compile time by both builds; k02 and k19 differ only under GC stress, on both builds (#2143).

Results: `results-a4e06ab10.txt` (the v0.12.0 column runs without GC stress).
