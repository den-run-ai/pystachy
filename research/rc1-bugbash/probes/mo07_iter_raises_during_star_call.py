class Boom:
    def __iter__(self):
        yield 1
        raise KeyError("mid-iteration")

def f(a: int, b: int) -> int:
    return a + b

try:
    print(f(*Boom()))
except KeyError as e:
    print("KeyError", e)
