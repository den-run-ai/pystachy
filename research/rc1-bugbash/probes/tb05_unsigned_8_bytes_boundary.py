for b in [b"\x7f\xff\xff\xff\xff\xff\xff\xff", b"\x80\x00\x00\x00\x00\x00\x00\x00"]:
    try:
        print(int.from_bytes(b, "big"))
    except OverflowError as e:
        print("OverflowError", e)
print(int.from_bytes(b"\x80\x00\x00\x00\x00\x00\x00\x00", "big", signed=True))
