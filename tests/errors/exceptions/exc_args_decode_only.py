# error: e.args of a UnicodeDecodeError is not supported: its args hold the bytes it could not decode, which no object value can hold; read str(e) or repr(e) instead
# a name that only except UnicodeDecodeError binds holds one: reading its args is rejected where
# it is compiled (elsewhere, a UnicodeDecodeError's args raise NotImplementedError where they are
# read: tests/deviations/exc_args_decode_error.py)
try:
    print(b"\xff".decode())
except UnicodeDecodeError as e:
    print(e.args)
