# error: local_class_called_twice.py:3: error: the result of make() is not supported: make.<locals>.Box is a class inside make(), which may run more than once, making a new class
# CPython makes a new class each time make() runs: it prints False
def make(n: int):
    class Box:
        def __init__(self, v: int) -> None:
            self.v = v

    return Box(n)


a = make(1)
b = make(2)
print(type(a) is type(b))
