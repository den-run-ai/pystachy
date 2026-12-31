# error: tuple_display_loop_mixed.py:4: error: cannot iterate over tuple[int,list[int]]: its items have different types
# a tuple display iterated where it is written, of items that no list display joins: rejected as
# before
for bad in (1, [2]):
    print(bad)
