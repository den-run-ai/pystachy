# int.to_bytes() and int.from_bytes() of 64-bit ints: lengths 0 to 16, both byte orders by position
# and by name, signed and unsigned, the bounds of each length, redundant sign bytes, bytes from a
# list and a tuple, round trips, and CPython's ValueError and OverflowError, in its order
print((1025).to_bytes(2, "big"), (1025).to_bytes(2, byteorder="little"), (5).to_bytes(), True.to_bytes())
print((0).to_bytes(0), (-1).to_bytes(1, signed=True), (255).to_bytes(1), (-128).to_bytes(1, "big", signed=True))
for x in [0, 1, 127, 128, 255, 256, -1, -128, -129, 65535, -32768, 2**31, -2**31, 2**62, 9223372036854775807, -9223372036854775807 - 1]:
    for n in [8, 9, 16]:
        s = x.to_bytes(n, "little", signed=True)
        print(x, n, s.hex(), int.from_bytes(s, "little", signed=True) == x, x.to_bytes(n, "big", signed=True).hex())
    if x >= 0:
        print(x.to_bytes(8).hex(), x.to_bytes(10, "little").hex(), int.from_bytes(x.to_bytes(12), "big") == x)

for length in range(0, 9):
    lo, hi = (-(1 << (8 * length - 1)), (1 << (8 * length - 1)) - 1) if 0 < length < 8 else (0, 0)
    if 0 < length < 8:
        print(length, lo.to_bytes(length, signed=True).hex(), hi.to_bytes(length, signed=True).hex(),
              ((1 << (8 * length)) - 1).to_bytes(length).hex())

print(int.from_bytes(b""), int.from_bytes(b"", signed=True), int.from_bytes(b"\x00\x01"), int.from_bytes(b"\x01\x00", "little"))
print(int.from_bytes(b"\xff"), int.from_bytes(b"\xff", signed=True), int.from_bytes(b"\x80\x00", byteorder="big", signed=True))
print(int.from_bytes(b"\xff" * 12 + b"\x80", "big", signed=True), int.from_bytes(b"\x00" * 20 + b"\x7f\xff\xff\xff\xff\xff\xff\xff"))
print(int.from_bytes(b"\x80" + b"\x00" * 7, signed=True), int.from_bytes(b"\x00" * 7 + b"\x80", "little", signed=True))
print(int.from_bytes(b"\x00\xff" * 1, "big", signed=True), int.from_bytes(b"\xff\x7f", "big", signed=True))
print(int.from_bytes([1, 2, 3]), int.from_bytes((255, 0), "little"), int.from_bytes(bytes([4, 5]), byteorder="big"))
total = 0
for v in range(-300, 300, 7):
    for order in ["big", "little"]:
        if int.from_bytes(v.to_bytes(3, order, signed=True), order, signed=True) != v:
            total += 1
print("round trip mismatches", total)

for case in range(9):
    try:
        if case == 0:
            print((256).to_bytes(1, "big"))
        elif case == 1:
            print((-1).to_bytes(2, "big"))
        elif case == 2:
            print((128).to_bytes(1, "big", signed=True))
        elif case == 3:
            print((-129).to_bytes(1, signed=True))
        elif case == 4:
            print((1).to_bytes(-1))
        elif case == 5:
            print((1).to_bytes(1, "middle"))
        elif case == 6:
            print((-1).to_bytes(-1, "middle"))
        elif case == 7:
            print(int.from_bytes(b"\x01", "Big"))
        else:
            print((1).to_bytes(0))
    except (ValueError, OverflowError) as e:
        print(case, type(e).__name__, e)
