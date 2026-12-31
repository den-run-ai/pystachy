b = b"hello world"
print(b.upper(), b.split(), b[1:4], b.find(b"o"), b.replace(b"l", b"L"))
print(bytes([65, 66]), list(b"ab"), b"x" * 3, b.hex()[:6])
