# An augmented assignment in a class body right after the statement that binds the name, of an
# immutable str, bytes, int or float (no in-place operation), binds the name to the result: the
# class attribute that objects and subclasses read, in the order CPython computes it.
def chunk() -> bytes:
    print("chunk")
    return bytes(range(3))


class Data:
    rawdata = b"The quick brown fox.\r\n"
    rawdata += chunk()
    rawdata += b"\r\nHello world.\n"
    text = "a"
    text += "b" * 2
    n = 10
    n -= 3
    n *= 2
    scale = 1.5
    scale *= 2


class Sub(Data):
    pass


print(Data.rawdata, len(Sub().rawdata), Data.text, Data.n, Sub.n, Data.scale)
