print((5).to_bytes(), (255).to_bytes(1), (0).to_bytes(0), int.from_bytes(b"\x01\x02", byteorder="little"))
try:
    (256).to_bytes()
except OverflowError as e:
    print("OverflowError", e)
