# The args of a UnicodeDecodeError hold the bytes it could not decode, which no object value
# holds: reading them raises NotImplementedError, where CPython gives ('utf-8', b'ok \xff', 3,
# 4, 'invalid start byte'). Catching it, str(e) and repr(e) are CPython's. A name that only
# except UnicodeDecodeError binds is rejected at compile time instead
# (tests/errors/exceptions/exc_args_decode_only.py).
data = b"ok \xff"
try:
    print(data.decode("utf-8"))
except ValueError as e:
    print("caught", type(e).__name__)
    print(str(e))
    print(repr(e))
    try:
        print(e.args)
    except NotImplementedError as missing:
        print("NotImplementedError:", missing)
