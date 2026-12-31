# random.randbytes() (lib/random.py, adapted): CPython's bytes for a seed, for lengths that fit a
# 32-bit word, span several and pass 64 bits, of the module's hidden instance and of a Random, and
# the error of a negative length
import random

random.seed(1)
print(random.randbytes(4), random.randbytes(0), random.randbytes(7))
for n in [1, 3, 8, 9, 16, 33]:
    print(n, random.randbytes(n).hex())
r = random.Random(5)
print(r.randbytes(3), r.randbytes(12).hex(), r.getrandbits(8))
r.seed(5)
print(r.randbytes(3) == b"|v\x9f", len(r.randbytes(1000)))
try:
    random.randbytes(-1)
except ValueError as e:
    print("ValueError:", e)
