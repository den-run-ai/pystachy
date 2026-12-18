# error: 'q' is None here, and giving it a int inside an if branch or a loop is not supported
def count(p=None, q=None) -> None:
    # the first pass skips q's :=, and a later one would give q its first value
    n = 0
    while [(p is not None and (q := 1)), print(p, q), (p := n + 1)] and n < 2:
        print("body", q)
        n += 1
    print("end", p, q)


count()
