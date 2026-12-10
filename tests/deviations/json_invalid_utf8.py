# Pystachy reads sys.stdin's bytes without checking them, where CPython decodes them as the locale
# says (see the text section of docs/language/compatibility.md), so loads() can receive text that is
# not UTF-8: json_invalid_utf8.in holds eight texts, the Latin-1 encodings of strs, separated by NUL
# bytes. loads() decodes such text as the character-by-character decoder did: a byte that starts no
# UTF-8 sequence is one character, in values, repeated keys and error positions, and no
# UnicodeDecodeError escapes.
import json
import sys


def main() -> None:
    for text in sys.stdin.read().split("\x00"):
        try:
            value = json.loads(text)
            print("V", ascii(json.dumps(value)), ascii(json.dumps(value, ensure_ascii=False)))
        except json.JSONDecodeError as exc:
            print("E", exc.msg, exc.pos, exc.lineno, exc.colno)


main()
