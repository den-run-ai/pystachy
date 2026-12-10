# error: _rt.static() takes the static's name, an identifier, as a str literal, and its count of words, from 1 to 65536, as an int literal
import _rt


def pys_word_of() -> int:
    return _rt.word(_rt.static("keep u", 1), 0)
