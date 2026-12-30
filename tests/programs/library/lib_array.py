# array (Pystachy's subset of CPython's C module: lib/_pystachy_array.py): arrays of the integer and
# floating-point type codes, made from lists, tuples, generators, ranges, bytes and other arrays;
# their items, range checks and conversions (an f holds a C float), item sizes, indexing,
# assignment and deletion, iteration, the list-like methods, tolist(), fromlist(), tobytes(),
# frombytes(), byteswap(), +, *, their in-place forms, comparisons, repr() and copies, with
# CPython's results and messages
import array
import copy
from array import array as A

print(array.typecodes, [A(c).itemsize for c in "bBhHiIlLqQfd"])
a = A('i', [1, 2, 3])
print(a, len(a), a[0], a[-1], a[1], a.typecode, a.itemsize, 2 in a, 7 in a, a.tolist(), list(a))
print(A('d'), A('q', ()), A('B', b'\x01\x02\xff'), A('h', (5, -5)), A('l', range(3)), A('d', (x / 2 for x in range(3))))
print(A('H', A('B', [1, 2])), A('i', A('i', [4, 5])), A('d', A('i', [6])), A('f', [0.1, 0.5, 1e300, -1e300]))
print(A('i', bytearray(b'\x01\x00\x00\x00')), A('b', b''), A('d', [1, 2, 3]))

# items: range checks and conversions of each integer code, and of the floating-point codes
for tc in "bBhHiIlLqQ":
    for v in (0, -1, 127, 128, -129, 255, 256, 32767, 32768, -32769, 65535, 65536, 2**31, -2**31 - 1, 2**32, 9223372036854775807, -9223372036854775807 - 1):
        try:
            print(tc, v, A(tc, [v])[0])
        except OverflowError as e:
            print(tc, v, "OverflowError", e)
    try:
        A(tc, [1.5])
    except TypeError as e:
        print(tc, "TypeError", e)
    print(tc, A(tc, [True, False]))
for tc in "fd":
    print(tc, A(tc, [3, -0.5, True, 3.4e38, 3.5e38, 9223372036854775807, 1e-50]))
    try:
        A(tc, ["x"])
    except TypeError as e:
        print(tc, "TypeError", e)
for bad in ("x", "ii", ""):
    try:
        A(bad)
    except (ValueError, TypeError, NotImplementedError) as e:
        print(type(e).__name__, e)
try:
    A('i', "123")
except TypeError as e:
    print("TypeError", e)
try:
    A('i', b'\x00\x00\x00')
except ValueError as e:
    print("ValueError", e)

# indexing, assignment and deletion
b = A('h', [10, 20, 30, 40])
b[0] = 11
b[-1] = -44
del b[1]
print(b, b[-3])
for i in (4, -5):
    for op in ("get", "set", "del"):
        try:
            if op == "get":
                print(b[i])
            elif op == "set":
                b[i] = 0
            else:
                del b[i]
        except IndexError as e:
            print(op, i, "IndexError", e)
try:
    b[0] = 100000
except OverflowError as e:
    print("OverflowError", e, b)

# the list-like methods
c = A('i', [1, 2, 3])
c.append(4)
c.extend([5, 6])
c.extend(A('i', [7]))
c.extend(x * 10 for x in range(2))
c.insert(0, -1)
c.insert(-1, 99)
c.insert(100, 100)
c.insert(-100, -100)
print(c, c.pop(), c.pop(0), c.pop(-2), c.index(3), c.index(7, 2), c.count(2), c.count(42))
c.remove(2)
c.reverse()
print(c)
for call in ("index", "remove", "extend", "pop", "empty"):
    try:
        if call == "index":
            c.index(42)
        elif call == "remove":
            c.remove(42)
        elif call == "extend":
            c.extend(A('h', [1]))
        elif call == "pop":
            c.pop(100)
        else:
            A('i').pop()
    except (ValueError, TypeError, IndexError) as e:
        print(call, type(e).__name__, e)
f = A('d')
f.fromlist([1.5, 2])
print(f)
try:
    f.fromlist([3.0, "x"])
except TypeError as e:
    print("TypeError", e, f)
g = A('B', [1, 2])
try:
    g.fromlist([3, 300])
except OverflowError as e:
    print("OverflowError", e, g)
try:
    g.extend([4, 400, 5])
except OverflowError as e:
    print("OverflowError", e, g)

# bytes
for tc in "bBhHiIlLqQfd":
    x = A(tc, [1, 2])
    data = x.tobytes()
    y = A(tc)
    y.frombytes(data)
    print(tc, len(data), data[:9], y == x)
h = A('H', [1, 258])
h.byteswap()
print(h, h.tobytes())
dd = A('d', [1.0])
dd.byteswap()
dd.byteswap()
print(dd, A('B', [1, 2]).tobytes(), A('i', [-1]).tobytes())
try:
    A('h').frombytes(b'\x01')
except ValueError as e:
    print("ValueError", e)

# operators, comparisons, repr and copies
p = A('i', [1, 2])
q = A('i', [3])
print(p + q, p * 2, 2 * p, p * 0, p * -1)
p += q
p *= 2
print(p)
p *= 0
print(p, len(p))
for bad in ("plus", "iplus", "kind"):
    try:
        if bad == "plus":
            print(A('i') + A('d'))
        elif bad == "iplus":
            r = A('i')
            r += A('h')
        else:
            print(A('i', [1]) + A('h', [1]))
    except TypeError as e:
        print(bad, "TypeError", e)
print(A('i', [1, 2]) == A('i', [1, 2]), A('i', [1, 2]) != A('i', [1, 3]), A('i', [1]) == A('d', [1.0]),
      A('i', [1, 2]) < A('i', [1, 3]), A('i', [1, 2]) < A('i', [1, 2, 0]), A('i', [2]) > A('i', [1, 9]),
      A('i', [1]) <= A('i', [1]), A('d', [0.5]) >= A('i', [1]), A('i') == A('i'))
e = A('d', [1.5, 2.5])
e2 = copy.copy(e)
e3 = copy.deepcopy(e)
e[0] = 9.0
print(e, e2, e3, e2 == e3, repr(A('f')), str(A('b', [-1])))
total = 0.0
for item in A('i', [1, 2, 3]):
    total += item
print(total, sum(A('d', [0.5, 0.25])), max(A('h', [3, 9, 1])), sorted(A('q', [3, 1, 2])), int(A('i', [5])[0]) * 2, A('d', [2.5])[0] * 2.0)

# an array extended with itself, by extend() and +=, doubles, as the C module copies its items first
s1 = A('i', [1, 2])
s1.extend(s1)
s1 += s1
print(s1, s1 + s1)
