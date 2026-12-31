log: list[str] = []

class S:
    def __len__(self) -> int:
        log.append("len")
        return 2
    def __iter__(self):
        log.append("iter")
        yield 1
        yield 2

print(list(S()), log)
log.clear()
print(tuple(S()), sorted(S()), log)
