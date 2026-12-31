class Src:
    def __init__(self, sink: list[int]) -> None:
        self.sink = sink
    def __iter__(self):
        self.sink.append(99)
        yield 1
        yield 2

def f(a: int, b: int) -> int:
    return a * 10 + b

sink: list[int] = []
print(f(*Src(sink)), sink)
