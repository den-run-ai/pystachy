# error: _rt.static() takes the static's name, an identifier, as a str literal
import _rt


def pys_word_of() -> int:
    return _rt.word(_rt.static("keep u"), 0)
