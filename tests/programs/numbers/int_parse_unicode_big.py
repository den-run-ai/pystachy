# pystachy: python-int
# int() of text that is not ASCII where ints grow past 64 bits: Unicode decimal digits and spaces,
# and the errors, whose messages show at most 200 characters of the text's repr
def attempt(s: str, base: int) -> str:
    try:
        return str(int(s, base))
    except ValueError as e:
        return "ValueError: " + str(e)


print(attempt("\u0661" * 25 + "\u0662", 10))
print(attempt("\u3000-" + "\uff19" * 30 + "\u2003", 10))
print(attempt("0x" + "\U0001d7d7" * 20, 0))
print(attempt("\U0001d7ce\U0001d7d8\U0001d7e2\U0001d7ec\U0001d7f6" * 6, 10))
print(attempt("9" * 30 + "\u00b2", 10))
print(attempt("\u0661_\u0662" * 12, 10))
print(attempt("\u0661__\u0662", 10))
print(attempt("1" * 25, 2))
print(attempt("\u0660" + "7" * 25, 0))
print(attempt("\u00e9" * 300, 10))
print(attempt("1" * 30 + "\x00", 10))
print(attempt("\u0661" * 4301, 10)[:60])
print(attempt("\u0661" * 4301 + "x", 10)[:60])
print(len(attempt("\u0661" * 4300, 10)))
