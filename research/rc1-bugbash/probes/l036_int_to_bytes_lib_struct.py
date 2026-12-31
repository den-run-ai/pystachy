import struct
n = 0x01020304
print(n.to_bytes(4, "big") == struct.pack(">I", n), n.to_bytes(4, "little") == struct.pack("<I", n))
