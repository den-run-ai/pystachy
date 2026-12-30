# A local given None, read before the empty list that a fill after it types (len(best) needs its
# type): list[int] | None, from that fill.
def longest_run(xs):
    best = None
    for x in xs:
        if best is None or len(best) < x:
            best = []
            best.append(x)
    return best


print(longest_run([1, 3, 2]), longest_run([2, 1]))
