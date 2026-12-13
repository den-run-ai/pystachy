# urllib.parse looks up the codec that quote() and unquote() are given as codecs.lookup() does:
# "utf.8" and "latin.1" name none, where "iso.8859.1" and "us.ascii" are aliases and "utf_8" and
# "latin_1" module names
from urllib.parse import quote, unquote

for name in ["utf.8", "latin.1", "Latin.1", "utf_8", "latin_1", "iso.8859.1", "us.ascii"]:
    try:
        print(repr(name), quote("\xe9" if "ascii" not in name else "a b", encoding=name))
    except LookupError as e:
        print(repr(name), "LookupError:", e)
    try:
        print(repr(name), repr(unquote("%41%42", encoding=name)))
    except LookupError as e:
        print(repr(name), "LookupError:", e)
