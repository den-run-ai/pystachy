# Documented deviation (lib/compatibility.md#array): Pystachy's arrays hold ints and floats, so the
# unicode type codes u and w raise NotImplementedError, where CPython makes an array of characters
# (and warns that u is deprecated); and the TypeError of hash() of an array names its class array,
# where CPython names it array.array. CPython prints "array('w', 'ab')" and
# "unhashable type: 'array.array'"
from array import array

for code in ("w", "u"):
    try:
        print(array(code, "ab"))
    except NotImplementedError as e:
        print("NotImplementedError:", e)
try:
    hash(array('i', [1]))
except TypeError as e:
    print("TypeError:", e)
