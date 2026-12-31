# pystachy: python-int
try:
    raise ValueError(2**80, "big")
except ValueError as e:
    print(e.args, str(e))
