def step() -> int:
    print("step")
    return 0


def test(n: int | None) -> None:
    b = bytearray(b"abc")
    try:
        print(len(b[:n]))
    except OverflowError:
        print("overflow")

    try:
        print(len(b[n::step()]))
    except ValueError:
        print("zero step")
    except OverflowError:
        print("overflow")


test(1 << 80)
