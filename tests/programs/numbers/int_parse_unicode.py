# int() and float() of text that is not ASCII: each Unicode decimal digit reads as its ASCII digit
# and each Unicode space as a space; another character ends what is read, and the error shows the
# text's repr (int()'s at most 200 characters of it)
RUNS = [0x660, 0x6F0, 0x7C0, 0x966, 0x9E6, 0xA66, 0xAE6, 0xB66, 0xBE6, 0xC66, 0xCE6, 0xD66,
        0xDE6, 0xE50, 0xED0, 0xF20, 0x1040, 0x1090, 0x17E0, 0x1810, 0x1946, 0x19D0, 0x1A80, 0x1A90,
        0x1B50, 0x1BB0, 0x1C40, 0x1C50, 0xA620, 0xA8D0, 0xA900, 0xA9D0, 0xA9F0, 0xAA50, 0xABF0, 0xFF10,
        0x104A0, 0x10D30, 0x11066, 0x110F0, 0x11136, 0x111D0, 0x112F0, 0x11450, 0x114D0, 0x11650, 0x116C0, 0x11730,
        0x118E0, 0x11950, 0x11C50, 0x11D50, 0x11DA0, 0x11F50, 0x16A60, 0x16AC0, 0x16B50, 0x1D7CE, 0x1D7D8, 0x1D7E2,
        0x1D7EC, 0x1D7F6, 0x1E140, 0x1E2F0, 0x1E4F0, 0x1E950, 0x1FBF0]


def attempt(f, s: str) -> str:
    try:
        return str(f(s))
    except ValueError as e:
        return "ValueError: " + str(e)


# every digit of every run (U+1D7CE on, five runs follow one another), read alone, before an
# ASCII digit, as a float and in base 16; the code points around a run are no digits
total = 0
for start in RUNS:
    row = ""
    for d in range(10):
        c = chr(start + d)
        total += int(c) * (d + 1) + int(c + "7", 16) + int(float(c + "." + c))
        row += str(int(c))
    print(hex(start), row, attempt(int, chr(start - 1)) if not chr(start - 1).isdecimal() else "-",
          attempt(int, chr(start + 10)) if not chr(start + 10).isdecimal() else "-")
print(total)
# digits of several scripts in one number, Unicode spaces around it and inside a float's exponent
print(int("\u0661\u0662\u0663"), int("\u0661" + "2" + "\uff13"), int("\u3000 \u2003-\U0001d7cf\U0001d7e0\u00a0\u0085"))
print(int("0x\uff11\uff12", 16), int("0b\U0001d7cf\U0001d7ce", 0), int("\uff10o\u0667", 0), attempt(int, "0x\uff46"))
print(float("\uff11.\uff15e\uff12"), float("\u2003-\u0665\u0660.\u0665 "), float("\u0661_\u0662"))
# what is not a decimal digit: superscripts, circled and fraction digits, letters, a decimal separator
for s in ["\u00b2", "1\u00b2", "\u2460", "\u00bd", "\u0661\u066b\u0665", "x\u0661", "1\u00e9",
          "\U0001d7cd", "\u0661 \u0662", "\u3000", "", "\u00a0+\u00a0", "1\x002", "\u0661\x00"]:
    print(ascii(s), attempt(int, s), attempt(float, s))
# int()'s message cuts the repr at 200 characters, wide ones and escapes too; float()'s does not
for s in ["x" * 199, "x" * 200, "\u00e9" * 300, "\u0661" * 150 + "\u00b2" + "x" * 100, "'" * 250 + '"',
          "\x01" * 210, "\U0001f600" * 201]:
    a = attempt(int, s)
    b = attempt(float, s)
    print(len(a), a[-12:], len(b), b[-12:])
# CPython's order: the syntax first, then the limit of 4300 digits, which non-ASCII digits count too
for s in ["\u0661" * 4301, "\u0660" * 4300, "\u0661" * 4300 + "x", "\u0661_" * 4300 + "_",
          " \u3000" + "\u0661" * 4301 + "\u2003"]:
    a = attempt(int, s)
    print(len(a), a[:40], a[-8:])
