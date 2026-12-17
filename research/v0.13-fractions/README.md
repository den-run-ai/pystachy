# #2135 fractions probes (9a8b77e21)

Each `.py` has CPython 3.13 output in its `.cpy`; `runprobes.sh` compares JIT, AOT, GC stress and v0.12.0 (which lacks `fractions`).
f02 mixes Fraction and int in a set display (rejected); f06 and f09 need `10 ** 30` outside Fraction (64-bit default).
