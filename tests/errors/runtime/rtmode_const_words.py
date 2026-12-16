# error: _rt.const() takes the constant's name, an identifier, as a str literal, and its words, from 1 to 256 64-bit int literals
import _rt


def pys_kind_of(kind: int) -> int:
    return _rt.word(_rt.const("kinds", kind), 0)
