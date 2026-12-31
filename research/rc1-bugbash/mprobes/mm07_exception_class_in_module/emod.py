class AppError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code

def fail(n: int) -> None:
    raise AppError(n, f"failed {n}")
