from enum import IntEnum

class Code(IntEnum):
    NOT_FOUND = 404

class HttpError(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code

try:
    raise HttpError(Code.NOT_FOUND)
except HttpError as e:
    print(e.code, e.code == 404)
