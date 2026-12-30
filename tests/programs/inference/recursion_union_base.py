# The base case returns an int and the recursive case a float: what the function returns is
# their union, which keeps each value as CPython has it.
def f(n):
    if n > 0:
        return f(n - 1) * 0.5
    return 1


print(f(0), f(1), f(2))
