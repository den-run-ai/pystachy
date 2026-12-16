# bytearray operations whose operand is another bytearray (extend, +=, + and slice assignment)
# read its bytes as they are, the bytearray itself included, without changing either operand

a = bytearray(b"abc")
b = bytearray(b"de")
a.extend(b)
print(a, b)
a.extend(a)
print(a)
e = bytearray()
e.extend(e)
e.extend(bytearray())
print(e, len(e))
a.extend(bytearray(b"xy"))
print(a)

c = bytearray(b"12")
c += bytearray(b"34")
print(c)
c += bytearray(b"5")
print(c)
d = bytearray()
d += d
print(d)
try:
    c += c
except BufferError as exc:
    print("BufferError", exc)
print(c)

f = bytearray(b"ab")
g = f + bytearray(b"cd")
h = f + f
print(f, g, h, g is f)
print(bytearray() + bytearray(), f + bytearray(b"z"))

s = bytearray(b"0123456789")
s[2:4] = bytearray(b"abcdef")
print(s)
s[0:6] = bytearray(b"X")
print(s)
s[3:3] = bytearray(b"--")
print(s)
s[-2:] = bytearray()
print(s)
s[1:5] = s
print(s)
s[::2] = bytearray(b"ABCDEFG")
print(s)
try:
    s[::2] = bytearray(b"short")
except ValueError as exc:
    print("ValueError", exc)
try:
    s[::0] = bytearray(b"x")
except ValueError as exc:
    print("ValueError", exc)
s[5:1] = bytearray(b"!")
print(s)

# the result is a new buffer: later changes to an operand leave it alone
t = bytearray(b"pq")
u = bytearray()
u.extend(t)
v = u + t
t[0] = 0x7A
u[1] = 0x79
w = bytearray(b"..")
w[0:1] = t
t[1] = 0x78
print(t, u, v, w)

# operands past a buffer's first allocation, so that each copy grows its target first
g1 = bytearray(b"0123456789abcdef")
g1.extend(g1)
g1.extend(g1)
print(len(g1), g1[:20], g1[-4:])
g2 = bytearray(b"k" * 20)
g2[3:5] = bytearray(b"Q" * 30)
print(len(g2), g2)
g2[0:0] = g2
print(len(g2), g2[:8], g2[-8:])
g3 = bytearray(b"ab")
g3[1:1] = bytearray(b"z" * 40)
print(len(g3), g3[:4], g3[-3:])
g4 = bytearray(b"m" * 30)
g4 += bytearray(b"n" * 30)
print(len(g4), g4[28:32], len(g4 + g4), (g4 + g4)[58:62])
