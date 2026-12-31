# pystachy: python-int
# int.to_bytes() and int.from_bytes() in a module of promoting ints: values past 64 bits both
# ways, signed and unsigned, the bounds of a length (-2**(8n-1) fits, 2**(8n-1) does not when
# signed), round trips of large values, and CPython's errors for them, also in their order with a
# promoting length; and a promoting receiver narrowed from an Optional
big = 2**100 + 12345
print(big.to_bytes(13, "big").hex(), big.to_bytes(16, "little").hex(), (-big).to_bytes(13, "big", signed=True).hex())
print(int.from_bytes(b"\xff" * 20), int.from_bytes(b"\xff" * 20, signed=True), int.from_bytes(b"\x80" + b"\x00" * 15, signed=True))
print(int.from_bytes(big.to_bytes(13)) == big, int.from_bytes((-big).to_bytes(14, "little", signed=True), "little", signed=True) == -big)
for k in [64, 65, 100, 127, 128, 200]:
    lo = -(2 ** (k - 1))
    hi = 2 ** (k - 1) - 1
    n = k // 8
    if k % 8 == 0:
        print(k, lo.to_bytes(n, signed=True).hex()[:6], hi.to_bytes(n, signed=True).hex()[:6], (2 ** k - 1).to_bytes(n).hex()[:6],
              int.from_bytes(lo.to_bytes(n, signed=True), signed=True) == lo)
    else:
        print(k, len((2 ** k).to_bytes(n + 1)), int.from_bytes((2 ** k).to_bytes(n + 1)) == 2 ** k)
x = 1
for i in range(80):
    x = x * 3 + i
s = x.to_bytes((x.bit_length() + 7) // 8, "little")
print(len(s), int.from_bytes(s, "little") == x, int.from_bytes(s[:8], "little"), (x % 1000).to_bytes(2).hex())
print((2**63).to_bytes(8).hex(), int.from_bytes(b"\x80" + b"\x00" * 7), (-(2**63)).to_bytes(8, signed=True).hex())
for case in range(5):
    try:
        if case == 0:
            print((2**64).to_bytes(8))
        elif case == 1:
            print((2**63).to_bytes(8, signed=True))
        elif case == 2:
            print((-(2**64)).to_bytes(9))
        elif case == 3:
            print((-(2**63) - 1).to_bytes(8, signed=True))
        else:
            print(big.to_bytes(13, "sideways"))
    except (ValueError, OverflowError) as e:
        print(case, type(e).__name__, e)


# (a promoting int's length past a C ssize_t raises only once every argument is evaluated, before
# the byteorder's TypeError; and a promoting receiver narrowed from an Optional)
def arg_len(tag: str, v: int | None) -> int | None:
    print("eval", tag)
    return v


def arg_order(tag: str, v: str | None) -> str | None:
    print("eval", tag)
    return v


def attempt(f) -> None:
    try:
        print(f())
    except (TypeError, ValueError, OverflowError) as e:
        print(type(e).__name__, e)


attempt(lambda: (1).to_bytes(arg_len("len", 2**70), arg_order("order", None)))
attempt(lambda: (1).to_bytes(byteorder=arg_order("order", None), length=arg_len("len", 2**63)))
attempt(lambda: (2**70).to_bytes(arg_len("len", 9), arg_order("order", "middle")))
y: int | None = 2**70
if y is not None:
    print(y.to_bytes(9).hex(), y.to_bytes(10, "little").hex())
