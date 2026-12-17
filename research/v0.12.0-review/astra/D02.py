def test(n: int) -> None:
    b = bytearray(b"abc")
    try:
        print(len(b[:n]))
    except OverflowError:
        print("overflow")


test(1 << 80)
