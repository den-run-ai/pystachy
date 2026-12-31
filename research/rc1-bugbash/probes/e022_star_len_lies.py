class Liar:
    def __len__(self) -> int:
        return 10
    def __iter__(self):
        yield "a"
        yield "b"

def f(x, y):
    return x + y

print(f(*Liar()), list(Liar()), len(list(Liar())))
