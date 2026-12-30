# error: none_then_empty_unfilled.py:5: error: cannot infer the type of 'acc' from None and an empty list; annotate it (acc: list[T] | None = None)
def run(n):
    acc = None
    if n > 0:
        acc = []
    return acc


print(run(1), run(0))
