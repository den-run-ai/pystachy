# error: _rt.const(): 'kinds' has the words 1, 2 where another function names it
import _rt


def pys_first_kind() -> int:
    return _rt.word(_rt.const("kinds", 1, 2), 0)


def pys_last_kind() -> int:
    return _rt.word(_rt.const("kinds", 1, 3), 1)
