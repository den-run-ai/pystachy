# error: 'p' is None here, and a while test that reads it before its := gives it a value is not supported
def count(p=None) -> None:
    # the continue brings a second pass, though the body ends in a break
    n = 0
    while [print(p), (p := n + 1)] and n < 2:
        n += 1
        if n < 2:
            continue
        break
    print("end", p)


count()
