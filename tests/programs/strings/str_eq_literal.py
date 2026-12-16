# str == and != against a str constant: a length test decides most of them before the bytes are
# compared, so cover equal and unequal byte lengths, equal lengths with other bytes, non-ASCII text
# (whose byte and character counts differ), the empty str, and strs built at run time
import sys


def tests(s: str) -> list[bool]:
    return [s == "abc", "abc" == s, s != "abc", "abc" != s, s == "", s != "", s == "é", s == "ab", s == "xé"]


def kind(word: str) -> str:
    if word == "if":
        return "keyword"
    elif word == "elif" or word == "else":
        return "branch"
    elif word == "naïve":
        return "accented"
    return "name"


words = ["abc", "abd", "ab", "abcd", "", "é", "e", "ab\0", "xé", "xé", "if", "elif", "else", "naïve", "naive"]
for w in words:
    print(repr(w), tests(w), kind(w))
built = "".join(["a", "b", "c"])
print(built == "abc", built != "abd", "a" + sys.argv[0][:0] + "bc" != "abc")
pieces = "if elif else naïve other".split()
print([kind(p) for p in pieces])
