# error: empty_never_filled_item_read.py:5: error: cannot infer the type of 'd', an empty dict so far: annotate it (d: dict[K, V] = {})
# a loop whose variable is read, even where it never runs: no guess
def f() -> None:
    d = {}
    print(d)
    for k in d:
        print(k + 1)


f()
