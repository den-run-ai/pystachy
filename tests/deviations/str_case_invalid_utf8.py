# Case methods keep a byte that begins no character and give it no case, among characters
# that they map as CPython does. sys.stdin reads such bytes (str_case_invalid_utf8.in) unchecked,
# where CPython decodes them as the locale says (docs/language/compatibility.md#unicode).
import sys

text = sys.stdin.read().rstrip("\n")
for word in text.split(" "):
    print(ascii(word), ascii(word.upper()), ascii(word.lower()), ascii(word.casefold()), ascii(word.title()),
          ascii(word.capitalize()), ascii(word.swapcase()), word.isupper(), word.islower(), word.istitle())
