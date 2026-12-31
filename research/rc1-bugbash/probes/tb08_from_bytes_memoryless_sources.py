import array
print(int.from_bytes(array.array("B", [1, 2]).tobytes(), "big"))
print(int.from_bytes(bytearray(b"\x00" * 10 + b"\x05"), "big"))
print(int.from_bytes(list(range(1, 4)), "little"))
