# A conditional expression whose arms are an int and a float (or a str and an int), where nothing
# expects a type: their union, which keeps each value as CPython has it, as a display's items
# join; also as a recursive function's only return.
def half(n):
    return 1 if n == 0 else n / 2


def decay(n):
    return 1 if n == 0 else decay(n - 1) / 2


def label(n):
    return "many" if n > 1 else n


x = 3 if len("ab") > 5 else 2.5
print(half(0), half(3), decay(0), decay(3), label(1), label(4), x)
