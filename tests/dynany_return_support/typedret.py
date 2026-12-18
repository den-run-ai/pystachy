def scale(x, flag):
    if flag:
        return 0.5
    y = x * 2
    return y


def first(xs, default):
    for x in xs:
        return x
    return default
