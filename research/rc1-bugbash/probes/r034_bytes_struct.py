import struct
b = struct.pack("<HiQ", 1, -2, 3)
print(len(b), struct.unpack("<HiQ", b), struct.calcsize("<HiQ"))
