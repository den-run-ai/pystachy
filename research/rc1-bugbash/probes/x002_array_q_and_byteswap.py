import array
a = array.array("H", [1, 256, 4660])
b = array.array("H", a)
b.byteswap()
print(b.tolist(), a.tobytes(), a.buffer_info()[1])
q = array.array("q", [-2**63, 2**63 - 1])
print(q.tolist())
