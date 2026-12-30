# Documented deviation: in a module whose ints are 64-bit (without # pystachy: python-int),
# int.from_bytes() of a value past 64 bits raises OverflowError, where CPython's int grows: CPython
# prints 18446744073709551615 and 9223372036854775808. A value that fits needs no opt-in, however
# many bytes give it
print(int.from_bytes(b"\x00" * 9 + b"\x7f\xff\xff\xff\xff\xff\xff\xff"))
for data in [b"\xff" * 8, b"\x80" + b"\x00" * 7]:
    try:
        print(int.from_bytes(data))
    except OverflowError as e:
        print("OverflowError:", e)
