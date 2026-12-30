# Documented deviation: secrets.randbits(k) of a k over 63 raises OverflowError, as Pystachy's ints
# are 64-bit (whatever the bits drawn, so that the call never succeeds by chance), where CPython
# returns an int of at most k bits: CPython prints True twice
import secrets

try:
    print(secrets.randbits(64).bit_length() <= 64)
except OverflowError as e:
    print("OverflowError:", e)
print(secrets.randbits(63).bit_length() <= 63)
