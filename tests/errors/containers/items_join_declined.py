# error: items_join_declined.py:5: error: expected int, got float: 'xs' holds int items; annotate it with their union (xs: list[int | float] = ...)
# (the union attempt fails at range(), which takes no float: the store is reported as before)
def first_count():
    xs = [1, 2]
    xs.append(2.5)
    for i in range(xs[0]):
        print(i)


first_count()
