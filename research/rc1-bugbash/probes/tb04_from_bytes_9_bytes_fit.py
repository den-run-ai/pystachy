for b in [b"\x00\x7f\xff\xff\xff\xff\xff\xff\xff", b"\xff\x80\x00\x00\x00\x00\x00\x00\x00"]:
    try:
        print(int.from_bytes(b, "big", signed=True))
    except OverflowError as e:
        print("OverflowError", e)
