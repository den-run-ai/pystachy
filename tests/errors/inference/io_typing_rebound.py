# error: expected file, got BinaryIO (compiling Contents.__init__() for the type of field 'value'
from typing import IO


class Contents:
    def __init__(self, source: IO[str]) -> None:
        source = open("/dev/null", "rb")
        self.value = source.read()


with open("/dev/null") as f:
    print(Contents(f).value)
