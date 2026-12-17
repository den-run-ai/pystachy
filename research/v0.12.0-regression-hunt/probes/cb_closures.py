from typing import Callable
def make(n: int) -> Callable[[], int]:
    def get() -> int:
        return n
    return get
fs = [make(i) for i in range(3)]
g = fs[1]
print([f() for f in fs], g == fs[1], g is fs[1], fs[0] == fs[1], fs.index(g), g in fs, fs.count(fs[2]))
hs = {f: f() for f in fs}
print(sorted(hs.values()), hs[g])
