# error: _rt.static(): 'rows' is 4 words where another function names it
import _rt


def pys_first_row() -> int:
    return _rt.word(_rt.static("rows", 4), 0)


def pys_last_row() -> int:
    return _rt.word(_rt.static("rows", 8), 7)
