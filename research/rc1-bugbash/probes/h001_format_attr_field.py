t = "{0.real}|{0.imag}"
try:
    print(t.format(5))
except NotImplementedError:
    print("NotImplementedError")
