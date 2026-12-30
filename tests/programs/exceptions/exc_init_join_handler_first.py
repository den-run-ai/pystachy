# Handlers that read the fields of an exception class without annotations, compiled before any
# construction of it: the constructions type its parameters, then the handlers
class ParseError(Exception):
    def __init__(self, line, msg="syntax error"):
        self.line = line
        self.msg = msg

    def __str__(self) -> str:
        return f"line {self.line}: {self.msg}"


def handle(f) -> str:
    try:
        f()
        return "ok"
    except ParseError as e:
        return f"caught {e.line + 1} {e} {e.msg.upper()}"


def boom() -> None:
    raise ParseError(41)


def quiet() -> None:
    pass


print(handle(boom), handle(quiet))
for s in ["12", "x"]:
    try:
        if not s.isdigit():
            raise ParseError(3, "not a number")
        print(int(s))
    except ParseError as e:
        print("error:", e, e.line, e.msg)
