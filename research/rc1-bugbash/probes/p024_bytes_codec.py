def encode(nums):
    out = b""
    for n in nums:
        out += n.to_bytes(2, "big", signed=True)
    return out

def decode(b):
    return [int.from_bytes(b[i:i + 2], "big", signed=True) for i in range(0, len(b), 2)]

data = encode([1, -1, 300, -32768, 32767])
print(data.hex(), decode(data))
