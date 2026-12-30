# A function without a return annotation that calls itself before its base case returns: the
# base case's return, which does not depend on the recursion, gives what it returns.
def count_down(n):
    if n > 0:
        return count_down(n - 1) + 1
    return 0


def total(xs):
    if xs:
        return xs[0] + total(xs[1:])
    return 0


def rev(s):
    if s:
        return rev(s[1:]) + s[0]
    return ""


def qs(xs):
    if len(xs) > 1:
        p = xs[0]
        return qs([x for x in xs[1:] if x < p]) + [p] + qs([x for x in xs[1:] if x >= p])
    return xs


def last(xs):
    if len(xs) > 1:
        return last(xs[1:])
    return xs[0]


print(count_down(5), total([1, 2, 3]), rev("hello"), qs([3, 1, 2, 5, 4]), last(["a", "b"]))
