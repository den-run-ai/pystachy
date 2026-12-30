# error: recursion_two_base_types.py:4: error: cannot infer what f() returns: it calls itself before a return statement does; annotate its return type (-> str | int)
def f(n):
    if n > 5:
        return f(n - 1)
    if n > 2:
        return "big"
    return 0


print(f(1))
