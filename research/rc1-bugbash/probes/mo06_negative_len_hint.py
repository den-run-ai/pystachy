class Neg:
    def __len__(self) -> int:
        return -1
    def __iter__(self):
        yield 1

try:
    print(list(Neg()))
except ValueError as e:
    print("ValueError", e)
