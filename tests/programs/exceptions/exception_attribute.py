# e.args of a ValueError the run time raises: its message, as its one argument (it was rejected)
try:
    print(int("x"))
except ValueError as e:
    print(e.args)
