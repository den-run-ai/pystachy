# os.urandom() (the system's getentropy(), 256 bytes a call): its lengths, including past 256, a
# fresh value each call, the error of a negative count, its forms of import, an optional import
# that finds it, and the random module with it present (its SystemRandom stays unmade:
# tests/deviations/lib_random.py)
import os
import random
from os import urandom

print(type(os.urandom(4)).__name__, len(os.urandom(0)), len(os.urandom(1)), len(urandom(256)), len(os.urandom(300)))
print(os.urandom(32) != os.urandom(32), os.urandom(0) == b"")
try:
    os.urandom(-1)
except ValueError as e:
    print("ValueError:", e)
try:
    from os import urandom as found
    ok = len(found(2)) == 2
except ImportError:
    ok = False
print(ok)
random.seed(4)
print(random.randint(1, 100))
