# error: 'p' is None here, and a while test that reads it before its := gives it a value is not supported
def consume(x, y):
    return 0


def count(p=None) -> None:
    # the positional argument runs before the keyword one
    n = 0
    while [consume(print(p), y=(p := n + 1)), n][0] == 0 and n < 2:
        n += 1
    print("end", p)


count()
