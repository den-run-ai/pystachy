# Two functions that call each other before either base case returns: each base case's literal
# gives what its function returns.
def f(n):
    if n > 0:
        return g(n - 1) + 1
    return 0


def g(n):
    if n > 0:
        return f(n - 1) * 2
    return 1


print(f(5), g(4))
