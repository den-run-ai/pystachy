# secrets (CPython's module, adapted: lib/secrets.py) over os.urandom(): the lengths and alphabets
# of tokens, the ranges of randbelow(), randbits() and choice(), compare_digest() and its
# TypeErrors, and the errors; never the random values themselves
import secrets
import string
from secrets import choice, randbelow, token_hex

print(len(secrets.token_bytes()), len(secrets.token_bytes(5)), len(secrets.token_bytes(0)), len(secrets.token_bytes(300)))
print(type(secrets.token_bytes(4)).__name__, secrets.DEFAULT_ENTROPY)
h = token_hex(16)
print(len(h), len(secrets.token_hex()), set(h) <= set("0123456789abcdef"), secrets.token_hex(0) == "")
u = secrets.token_urlsafe(16)
print(len(u), len(secrets.token_urlsafe()), len(secrets.token_urlsafe(1)), len(secrets.token_urlsafe(3)),
      set(u) <= set(string.ascii_letters + string.digits + "-_"), "=" not in secrets.token_urlsafe(5))
print(secrets.token_bytes(32) != secrets.token_bytes(32))

for n in (1, 2, 3, 10, 255, 256, 1000, 2**31, 2**62 + 1):
    print(n, all([0 <= randbelow(n) < n for _ in range(200)]))
print(randbelow(1), secrets.randbits(0))
for k in (1, 7, 8, 9, 31, 56, 57, 63):
    bits = [secrets.randbits(k) for _ in range(200)]
    print(k, all([b >= 0 and b.bit_length() <= k for b in bits]))
print(max([secrets.randbits(1) for _ in range(200)]) <= 1)

items = ["a", "b", "c"]
print(all([choice(items) in items for _ in range(100)]), choice("xyz") in "xyz", choice((4, 5, 6)) in (4, 5, 6), choice([7]))

print(secrets.compare_digest(b"abc", b"abc"), secrets.compare_digest(b"abc", b"abd"), secrets.compare_digest("ab", "ab"),
      secrets.compare_digest("ab", "abc"))

for bad in ("randbelow0", "randbelow-1", "randbits", "token", "choice"):
    try:
        if bad == "randbelow0":
            randbelow(0)
        elif bad == "randbelow-1":
            randbelow(-1)
        elif bad == "randbits":
            secrets.randbits(-1)
        elif bad == "token":
            secrets.token_bytes(-1)
        else:
            empty: list[int] = []
            choice(empty)
    except (ValueError, IndexError) as e:
        print(bad, type(e).__name__, e)

# compare_digest()'s TypeErrors, as CPython's _operator gives them: two strs with a non-ASCII
# character, a str with bytes (the first that is no buffer), and two objects that are neither
print(secrets.compare_digest(b"", b""), secrets.compare_digest("", ""), secrets.compare_digest(b"a", b""))
try:
    secrets.compare_digest("abc", b"abc")
except TypeError as e:
    print("TypeError:", e)
try:
    secrets.compare_digest(b"abc", "abc")
except TypeError as e:
    print("TypeError:", e)
try:
    secrets.compare_digest("abc", "\u00e9")
except TypeError as e:
    print("TypeError:", e)
try:
    secrets.compare_digest(1, b"x")
except TypeError as e:
    print("TypeError:", e)
try:
    secrets.compare_digest("x", 1)
except TypeError as e:
    print("TypeError:", e)
