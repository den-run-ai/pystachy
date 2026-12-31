# A local exception class of a function that may run more than once: one class serves every run
# where each raise of it is inside a try of the same run that catches it (by its name, a base's,
# a builtin base's without binding a name, or a bare except) and does not raise it again.
def parse(s: str) -> int | None:
    class ParseError(Exception):
        pass

    try:
        if not s.isdigit():
            raise ParseError(s)
        return int(s)
    except ParseError:
        return None


def check(s: str) -> str:
    class BadInput(ValueError):
        def __init__(self, what: str) -> None:
            super().__init__(f"bad: {what}")
            self.what = what

    try:
        if s == "":
            raise BadInput("empty")
        return "ok"
    except BadInput as e:
        return str(e) + " " + e.what + " " + type(e).__name__


def safe_div(a: int, b: int) -> str:
    class DivError(ArithmeticError):
        pass

    try:
        if b == 0:
            raise DivError("zero")
        return str(a // b)
    except ArithmeticError:
        return "error"


def classify(n: int) -> str:
    class Bad(Exception):
        pass

    class Worse(Bad):
        pass

    try:
        if n < 0:
            raise Worse("negative")
        if n == 0:
            raise Bad("zero")
        return "ok"
    except Worse as e:
        return "worse " + str(e)
    except Bad as e:
        return "bad " + str(e) + " " + repr(e) + " " + str(isinstance(e, Worse))


def first_neg(xs: list[int]) -> int:
    class Found(Exception):
        def __init__(self, i: int) -> None:
            super().__init__(i)
            self.i = i

    try:
        for i, x in enumerate(xs):
            if x < 0:
                raise Found(i)
    except Found as f:
        return f.i
    return -1


def nested(n: int) -> str:
    class Stop(Exception):
        pass

    out = ""
    try:
        try:
            if n > 1:
                raise Stop("deep")
            out += "a"
        finally:
            out += "f"
    except:
        out += "caught"
    return out


print(parse("12"), parse("x"), parse("7"))
print(check(""), check("x"), check(""))
print(safe_div(6, 3), safe_div(1, 0))
print(classify(1), classify(0), classify(-1))
print(first_neg([1, -2]), first_neg([1]), first_neg([-1]))
print(nested(1), nested(2))
