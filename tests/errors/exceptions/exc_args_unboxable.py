# error: a program that reads an exception's args (e.args) keeps every exception's arguments as object values, and a bytes value cannot become an Any value
# a program that reads an exception's args keeps each exception's arguments as object values,
# which a bytes (or a typed dict, whose items are typed) is not
try:
    raise ValueError("raw", b"\x00\x01")
except ValueError as e:
    print(e.args)
