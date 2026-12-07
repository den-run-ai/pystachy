# The code-point items, slices, searches and iteration of strs that mix ASCII with characters of
# 2, 3 and 4 bytes, in orders that move a str's position hint forwards, backwards and far: each
# result is CPython's, whatever the hint held before
ALPHABET = ["a", "b", "é", "ß", "€", "中", "😀", "\U0010ffff", "\x00", "z"]
NONE = -1000


def rand(state: list[int], n: int) -> int:
    state[0] = (state[0] * 1103515245 + 12345) % 2147483648
    return state[0] // 65536 % n


def make(state: list[int], n: int) -> str:
    s = ""
    for _ in range(n):
        s += ALPHABET[rand(state, len(ALPHABET))]
    return s


def bound(state: list[int], n: int) -> int:
    return rand(state, 2 * n + 7) - n - 3


def items(s: str, state: list[int]) -> str:
    # forwards, backwards, then random indices, some past either end
    n = len(s)
    out = ""
    for i in range(n):
        out += s[i]
    for i in range(n - 1, -1, -1):
        out += s[i]
    total = 0
    for _ in range(12):
        i = bound(state, n)
        try:
            c = s[i]
            out += c
            total += ord(c) * (i + 7)
        except IndexError as error:
            out += "!"
            total += len(str(error))
    return repr(out) + " " + str(total)


def slices(s: str, state: list[int]) -> str:
    out: list[str] = []
    n = len(s)
    for _ in range(6):
        lo = bound(state, n)
        hi = bound(state, n)
        out.append(s[lo:hi])
        out.append(s[lo:])
        out.append(s[:hi])
    for st in [2, 3, -1, -2, -5, 7]:
        lo = bound(state, n)
        hi = bound(state, n)
        out.append(s[lo:hi:st])
        out.append(s[::st])
        out.append(s[lo::st])
        out.append(s[:hi:st])
    return repr("|".join(out))


def searches(s: str, state: list[int]) -> str:
    out: list[int] = []
    n = len(s)
    for _ in range(6):
        a = rand(state, n + 1)
        b = a + rand(state, 4)
        needle = s[a:b] if rand(state, 3) != 0 else ALPHABET[rand(state, len(ALPHABET))]
        st = bound(state, n)
        en = bound(state, n)
        out.append(s.find(needle))
        out.append(s.rfind(needle))
        out.append(s.find(needle, st))
        out.append(s.rfind(needle, st, en))
        out.append(s.count(needle))
        out.append(s.count(needle, st, en))
        out.append(1 if s.startswith(needle, st) else 0)
        out.append(1 if s.endswith(needle, st, en) else 0)
        out.append(1 if s.startswith(needle, st, en) else 0)
        try:
            out.append(s.index(needle, st, en))
        except ValueError:
            out.append(-2)
        try:
            out.append(s.rindex(needle, st))
        except ValueError:
            out.append(-3)
    return " ".join([str(x) for x in out])


def walks(s: str) -> str:
    forward = ""
    for c in s:
        forward += c
    backward = ""
    for c in reversed(s):
        backward += c
    chars = list(s)
    same = forward == s and backward == s[::-1] and "".join(chars) == s and len(chars) == len(s)
    return str(same) + " " + str(len(s)) + " " + str(sum([ord(c) for c in chars]))


state = [2024]
for k in range(36):
    s = make(state, k % 12 * 2 + k // 12)
    t = s.upper() + make(state, 3)  # (a fresh result, whose code points nothing has counted)
    print(k, items(s, state), walks(s))
    print(k, slices(s, state))
    print(k, searches(s, state))
    print(k, items(t, state), slices(t, state), searches(t, state))
for c in [0, 65, 127, 128, 2047, 2048, 55295, 57344, 65535, 65536, 1114111]:
    s = "a" + chr(c) + "b"
    print(c, len(s), ord(s[1]), s[1:2] == chr(c), s.find(chr(c)), s[::-1][1] == chr(c))
