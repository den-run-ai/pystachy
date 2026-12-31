# error: local_class_multirun_in_loop.py:6: error: a class inside a function is not supported: its statement is inside a for loop of kinds(), which may run it more than once or
# a class statement in a for loop runs each time the loop does: CPython makes two classes
def kinds(n: int) -> list[str]:
    out = []
    for i in range(n):
        class K:
            pass
        out.append(K.__name__)
    return out
print(kinds(2))
