# error: tuple_display_loop_enum.py:12: error: cannot iterate over tuple[Code,Code,int]: its items have different types; as a list display it fails with: expected Code, got int
# a loop over a tuple display whose list display is rejected too (an IntEnum member beside an
# int): the error names why
from enum import IntEnum


class Code(IntEnum):
    NOT_FOUND = 404
    TEAPOT = 418


for c in (Code.NOT_FOUND, Code.TEAPOT, 500):
    print(int(c), c == 404)
