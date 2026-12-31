# An int argument compiles a function for it (#711), and float storage holds an int (#1534); a
# float parameter's int default is kept as it is too, as CPython keeps it
def scale(v: float, k: float = 2) -> float:
    return v * k


print(scale(1.5), repr(scale(1.5, 0.5)))
