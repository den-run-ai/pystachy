# An exception class's __init__ without annotations: one class, whose parameters take the types
# that its constructions pass (code an int from both raises, msg a str), as if annotated
class AppError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code
        self.msg = msg


def load(name: str) -> str:
    if name == "":
        raise AppError(400, "empty name")
    if not name.isalpha():
        raise AppError(422, f"bad name {name!r}")
    return name.upper()


for name in ["ok", "", "x1"]:
    try:
        print(load(name))
    except AppError as e:
        print(e.code + 1, e.msg, str(e), repr(e), e.args, type(e.code).__name__)


class Limits(Exception):
    def __init__(self, lo, hi, unit="s"):
        self.lo = lo
        self.hi = hi
        self.unit = unit


try:
    raise Limits(1.5, 2.5)
except Limits as e:
    print(e.hi - e.lo, e.unit, e.args, str(e))
try:
    raise Limits(0.0, 9.75, unit="ms")
except Limits as e:
    print(e.lo, e.hi, e.unit, e.args)
