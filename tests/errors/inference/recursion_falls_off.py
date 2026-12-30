# error: recursion_falls_off.py:5: error: cannot infer what f() returns: it calls itself before a return statement does; annotate its return type (-> int | None)
# (it may end without a return, which returns None: what the recursion returns is not one type)
def f(n):
    if n > 0:
        return f(n - 1) + 1
    elif n == 0:
        return 0


print(f(3), f(-1))
