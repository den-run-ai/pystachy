# error: cannot infer the type of field 'xs', an empty list so far, where it is read here before code that fills it
# A field given [] read before its only fill, in a list comprehension that indexes the fill's
# object with its own variable i (it once reported i as not defined); CPython prints [], then
# [0] [1] (#118)
class B:
    def __init__(self) -> None:
        self.xs = []


def run(bs: list["B"]) -> None:
    print(bs[0].xs)
    [bs[i].xs.append(i) for i in range(len(bs))]
    print(bs[0].xs, bs[1].xs)


run([B(), B()])
