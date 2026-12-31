# int.to_bytes() and int.from_bytes() of 64-bit ints: lengths 0 to 16, both byte orders by position
# and by name, signed and unsigned, the bounds of each length, redundant sign bytes, bytes from a
# list and a tuple, round trips, and CPython's ValueError and OverflowError, in its order; receivers
# narrowed from an Optional, and the order of the arguments' evaluation and of their errors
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


# (a receiver narrowed from an Optional, by "is not None", a walrus and assert, and one that is None)
def maybe(v: int | None) -> int | None:
    return v


opt_x: int | None = 5
if opt_x is not None:
    print(opt_x.to_bytes(1), opt_x.to_bytes(2, "little"))
if (opt_w := maybe(258)) is not None:
    print(opt_w.to_bytes(2))
opt_z = maybe(7)
assert opt_z is not None
print(opt_z.to_bytes(1, byteorder="big"))
try:
    print(maybe(None).to_bytes(1))
except AttributeError as e:
    print("AttributeError", e)


# (every argument evaluated in the call's order before any is converted, then CPython's order: the
# length, the byteorder's type, signed's truth, then the byteorder's value and the value's range;
# from_bytes() checks the byteorder before it converts the bytes)
def arg_len(tag: str, v: int | None) -> int | None:
    print("eval", tag)
    return v


def arg_order(tag: str, v: str | None) -> str | None:
    print("eval", tag)
    return v


def arg_items(tag: str, v: list[int]) -> list[int]:
    print("eval", tag)
    return v


class Sign:
    def __bool__(self) -> bool:
        print("bool")
        return True


def attempt(f) -> None:
    try:
        print(f())
    except (TypeError, ValueError, OverflowError) as e:
        print(type(e).__name__, e)


attempt(lambda: (1).to_bytes(arg_len("len", None), arg_order("order", "big")))
attempt(lambda: (1).to_bytes(byteorder=arg_order("order", "big"), length=arg_len("len", None)))
attempt(lambda: (1).to_bytes(arg_len("len", 2), arg_order("order", None)))
attempt(lambda: (1).to_bytes(byteorder=arg_order("order", None), length=arg_len("len", -1)))
attempt(lambda: (1).to_bytes(arg_len("len", None), "big", signed=Sign()))
attempt(lambda: (1).to_bytes(arg_len("len", -1), arg_order("order", "middle"), signed=Sign()))
attempt(lambda: (1).to_bytes(arg_len("len", -1), arg_order("order", "big"), signed=Sign()))
attempt(lambda: (256).to_bytes(signed=Sign(), length=arg_len("len", 1)))
attempt(lambda: int.from_bytes(arg_items("data", [300]), arg_order("order", "middle")))
attempt(lambda: int.from_bytes(arg_items("data", [300]), byteorder=arg_order("order", "big")))
attempt(lambda: int.from_bytes(b"\x01", arg_order("order", None), signed=Sign()))
attempt(lambda: int.from_bytes(byteorder=arg_order("order", "little"), bytes=arg_items("data", [1, 2]), signed=Sign()))


# (from_bytes() of an iterator makes it where the argument is, evaluates and checks the later
# arguments, and only then iterates it: of a generator expression, map(), range() and reversed(),
# by position and by name)
fb_log: list[str] = []


def fb_item(x: int) -> int:
    fb_log.append("item%d" % x)
    return x


def fb_order(v: str) -> str:
    fb_log.append("order")
    return v.lower()


def fb_seq(xs: list[int]) -> list[int]:
    fb_log.append("seq")
    return xs


class FbSign:
    def __bool__(self) -> bool:
        fb_log.append("bool")
        return False


attempt(lambda: int.from_bytes((fb_item(x) for x in fb_seq([1, 2])), fb_order("BIG")))
print(fb_log)
fb_log.clear()
attempt(lambda: int.from_bytes(map(fb_item, fb_seq([1, 2])), byteorder=fb_order("Little"), signed=FbSign()))
print(fb_log)
fb_log.clear()
attempt(lambda: int.from_bytes(byteorder=fb_order("BIG"), bytes=(fb_item(x) for x in fb_seq([3]))))
print(fb_log)
fb_log.clear()
attempt(lambda: int.from_bytes((fb_item(x) for x in fb_seq([1, 2])), fb_order("middle"), signed=FbSign()))
print(fb_log)
fb_log.clear()
attempt(lambda: int.from_bytes(map(fb_item, fb_seq([1, 300])), fb_order("big")))
print(fb_log)
fb_log.clear()
attempt(lambda: int.from_bytes(range(3), fb_order("BIG")))
attempt(lambda: int.from_bytes(reversed(fb_seq([1, 2])), fb_order("big")))
print(fb_log)
