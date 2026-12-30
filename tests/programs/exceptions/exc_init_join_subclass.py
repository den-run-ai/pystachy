# Subclasses of an exception class without annotations: their __init__ passes the base's its
# types (super().__init__(...) and Base.__init__(self, ...)), as constructions of it do
class AppError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


class NotFound(AppError):
    def __init__(self, path):
        super().__init__(404, f"no {path}")
        self.path = path


class Teapot(AppError):
    def __init__(self) -> None:
        AppError.__init__(self, 418, "teapot")


for exc in [AppError(500, "boom"), NotFound("/x"), Teapot()]:
    try:
        raise exc
    except AppError as e:
        print(type(e).__name__, e.code, e, e.args)
try:
    raise NotFound("/y")
except NotFound as e:
    print(e.path, e.code)
