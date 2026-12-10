# Strict and replacing encodes of a str that holds bytes beginning no character, which sys.stdin
# reads (str_encode_invalid_utf8.in) unchecked where CPython decodes them as the locale says
# (docs/language/compatibility.md): each such byte is one character, as len() and ord() count it,
# also the first byte of an overlong sequence or of one past U+10FFFF (#1587). ASCII encodes none of
# them, Latin-1 each as its byte; a surrogate's three bytes and a valid sequence stay one character.
import sys

text = sys.stdin.read().rstrip("\n")
for word in text.split(" "):
    print(len(word), [hex(ord(c)) for c in word], word.encode("ascii", "replace"))
    for codec in ["ascii", "latin-1"]:
        try:
            print(" ", codec, word.encode(codec))
        except UnicodeEncodeError as e:
            print(" ", codec, e)
