for n in [0, 1, 255, 256, 65535, 2**31, 2**62]:
    b = n.to_bytes(8, "big")
    print(b.hex(), int.from_bytes(b, "big"), int.from_bytes(b, "little"))
