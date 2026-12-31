# error: recursion_none_arith.py:7: error: cannot infer what f() returns: it calls itself before a return statement does; annotate its return type (compiling f(int) for the call at
# arithmetic on what the recursion returns, where the only other return returns None: -> None
# would not compile (None + 1), so the error names no annotation
def f(n):
    if n == 0:
        return
    return f(n - 1) + 1


print(f(0))
