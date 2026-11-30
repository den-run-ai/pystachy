# pystachy: python-int
# round(x, n) of ints in a module that opts in (docs/python-int.md): x for n >= 0 or None, else the
# nearest multiple of 10**-n, halfway cases to the even multiple, exactly (#1777): results past 64
# bits of 64-bit ints, ints past 64 bits, and an n past the digits of x, which rounds it to 0.
import sys


def nearest(x: int, n: int):
    return round(x, n)


places = [-40, -31, -30, -29, -20, -19, -18, -17, -2, -1, 0, 3]
xs = [0, 5, 15, 25, -15, -25, 2 ** 63 - 1, -2 ** 63, 2 ** 63 - 3, -2 ** 63 + 3, 4999999999999999999,
      5 * 10 ** 18, -5 * 10 ** 18, 15 * 10 ** 18, 9 * 10 ** 18, -9 * 10 ** 18, 2 ** 63, 2 ** 64 - 1, 2 ** 64,
      -2 ** 64, 10 ** 30, -10 ** 30, 10 ** 30 + 50, 10 ** 30 + 150, 5 * 10 ** 29, 15 * 10 ** 29, 25 * 10 ** 29,
      -25 * 10 ** 29, 2 ** 100, -2 ** 100]
for x in xs:
    print(x, [nearest(x, n) for n in places], round(x, None) == x, round(x, -1) - x, round(x, 2) == x)
# 64-bit operands, typed as such: the result past 64 bits
print(round(sys.maxsize, -1), round(sys.maxsize, -18), round(sys.maxsize, -19), round(sys.maxsize, -20))
print(round(9223372036854775807, -1), round(-9223372036854775808, -1), round(-9223372036854775808, -19))
print(round(9223372036854775805, -1), round(-9223372036854775805, -1), round(len("abc"), -1), round(ord("x"), -2))
# pseudo-random ints of up to 220 bits, a quarter of them halfway between two multiples
seed = 7


def rnd() -> int:
    global seed
    seed = (seed * 1103515245 + 12345) % 2147483648
    return seed


h = 0
for i in range(3000):
    x = rnd()
    for _ in range(rnd() % 8):
        x = x * 2147483648 + rnd()
    n = -(rnd() % 70)
    if rnd() % 4 == 0 and n < 0:
        x = x // 10 ** -n * 10 ** -n + 5 * 10 ** (-n - 1)
    if rnd() % 2 == 0:
        x = -x
    h = (h * 1000003 + round(x, n) % 1000000007) % 2147483647
print(h)
