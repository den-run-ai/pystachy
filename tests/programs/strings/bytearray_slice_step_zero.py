# A slice with step 0 fails before its value is read, as CPython reads the slice first:
# an int or str value, bytes out of range and an iterable's items are not looked at.
def values() -> list[int]:
    print("values read")
    return [1, 2, 3]


class Items:
    def __iter__(self):
        print("iterated")
        return iter([1, 2])


b = bytearray(b"abcd")
try:
    b[::0] = 1
except (ValueError, TypeError) as e:
    print("int", type(e).__name__, e)
try:
    b[::0] = "s"
except (ValueError, TypeError) as e:
    print("str", type(e).__name__, e)
try:
    b[::0] = b"xyz"
except ValueError as e:
    print("bytes", e)
try:
    b[::0] = [1, 2, 300]
except ValueError as e:
    print("range", e)
try:
    b[1:3:0] = b
except ValueError as e:
    print("self", e)
try:
    b[::0] = Items()
except ValueError as e:
    print("iterable", e)
try:
    b[::0] = values()
except ValueError as e:
    print("call", e)
try:
    del b[::0]
except ValueError as e:
    print("del", e)
# with a step other than 0, the value is checked as before
for step in (1, 2, -1):
    try:
        b[::step] = 1
    except TypeError as e:
        print(step, "TypeError", e)
c = bytearray(b"abcd")
c[::2] = Items()
print(c, b)
