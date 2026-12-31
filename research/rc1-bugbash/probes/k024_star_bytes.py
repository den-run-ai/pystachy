def f(a, b, c):
    return a + b + c

print(f(*b"abc"))
print(*bytearray(b"hi"))
print(max(*b"\x05\x09\x01"))
