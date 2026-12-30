# error: assigning an exception's args (e.args = ...) is not supported; reading them is
try:
    raise ValueError("a")
except ValueError as e:
    print(e.args)
    e.args = ("b",)
    print(e.args)
