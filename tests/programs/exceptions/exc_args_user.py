# e.args of the program's exception classes: the constructor's arguments (BaseException.__new__),
# then what super().__init__() takes; raise E without a call; an OSError subclass's own __init__
class Plain(Exception):
    pass


class NoSuper(Exception):
    def __init__(self, a: int, b: str) -> None:
        self.a = a


class WithSuper(Exception):
    def __init__(self, a: int, b: str) -> None:
        super().__init__(f"{b}:{a}")
        self.a = a


class Twice(ValueError):
    def __init__(self, x: int) -> None:
        super().__init__(x)
        super().__init__(x, x + 1)


class Missing(KeyError):
    pass


class Disk(OSError):
    def __init__(self, path: str) -> None:
        self.path = path


class Disk2(OSError):
    def __init__(self, path: str) -> None:
        super().__init__(5, "io", path)


def show(e: Exception) -> None:
    print(type(e).__name__, e.args, str(e), repr(e))


for k in range(9):
    try:
        if k == 0:
            raise Plain("p", 1)
        elif k == 1:
            raise Plain
        elif k == 2:
            raise NoSuper(3, "x")
        elif k == 3:
            raise WithSuper(4, "y")
        elif k == 4:
            raise Twice(7)
        elif k == 5:
            raise Missing("key")
        elif k == 6:
            raise Disk("/p")
        elif k == 7:
            raise Disk2("/q")
        else:
            raise Plain()
    except Exception as e:
        show(e)

try:
    raise WithSuper(1, "z")
except WithSuper as w:
    print(w.args, w.a)

made = NoSuper(9, "w")
print(made.args, made.a)
objs = [WithSuper(2, "v"), WithSuper(5, "u")]
print([o.args for o in objs])
