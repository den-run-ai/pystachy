def fmt(x, *, sep=", ", end="!"):
    return sep.join(str(i) for i in x) + end

print(fmt([1, 2]), fmt([1, 2], sep="|"), fmt([3], end="?"))
try:
    fmt([1], "x")
except TypeError as e:
    print("TypeError", e)
