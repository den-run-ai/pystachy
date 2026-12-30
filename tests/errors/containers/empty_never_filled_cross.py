# error: empty_never_filled_cross.py:5: error: cannot infer the type of 'd', an empty dict so far: annotate it (d: dict[K, V] = {})
# compared with an empty display of another kind: no guess, and the message is the one for d
def f() -> None:
    d = {}
    print(d == [])


f()
