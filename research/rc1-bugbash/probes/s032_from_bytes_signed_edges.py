for b in [b"\x80", b"\x7f", b"\xff\xff", b"\x00\x80", b"\x80\x00\x00\x00\x00\x00\x00\x00"]:
    print(int.from_bytes(b, "big", signed=True), int.from_bytes(b, "little", signed=True))
