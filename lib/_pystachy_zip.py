"""zip() of a run-time number of iterables, zip(*rows), as a generator of the subset.

Pystachy's own module, after CPython 3.13's zip object (Python/bltinmodule.c): where a for loop,
a comprehension or a consumer takes the items of zip(*rows) and rows' length only the run time
knows, the compiler takes rows' items into a new list, as CPython takes them into the call's
argument tuple, and steps through this generator of it. The compiler loads this module for a
program that calls zip() with a starred argument (analysis.zip_packs, Loader.program); programs
do not import it, it runs no code, and its function is compiled where a program needs it.
"""


def zip_star(rows):
    # The items of zip(*rows) of the iterables rows holds (lists, strs, tuples): a tuple of each
    # one's next item in order, until the first one that has none, as CPython's zip takes them (an
    # earlier one's item is taken); of no iterable, none. Each is read at its current length, as
    # a list's iterator reads it
    if len(rows) == 0:
        return
    i = 0
    while True:
        item = []
        for r in rows:
            if i >= len(r):
                return
            item.append(r[i])
        yield tuple(item)
        i += 1
