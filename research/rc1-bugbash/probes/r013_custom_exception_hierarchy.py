class AppError(Exception):
    pass
class NotFound(AppError):
    def __init__(self, key: str) -> None:
        super().__init__(f"missing {key}")
        self.key = key

def look(k: str) -> int:
    raise NotFound(k)

try:
    look("q")
except AppError as e:
    print(type(e).__name__, e, isinstance(e, NotFound))
