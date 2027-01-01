# error: assigning an exception's args (e.args = ...) is not supported; reading them is
# An exception class's object, whose args the program reads (#2300): assigning them is the limit,
# as for an except clause's exception (exc_args_store.py). CPython prints ('b',) b.
class E(Exception):
    pass


e = E("a")
print(e.args)
e.args = ("b",)
print(e.args, str(e))
