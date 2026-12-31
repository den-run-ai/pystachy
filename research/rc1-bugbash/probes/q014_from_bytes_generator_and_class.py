class Bytesish:
    def __iter__(self):
        yield 1
        yield 0

print(int.from_bytes((x for x in [2, 1]), "little"), int.from_bytes(Bytesish(), "big"))
