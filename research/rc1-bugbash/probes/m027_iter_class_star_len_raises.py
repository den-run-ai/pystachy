class S:
    def __len__(self) -> int:
        raise ValueError("no len")
    def __iter__(self):
        yield 1

try:
    print(list(S()))
except ValueError as e:
    print("ValueError", e)
