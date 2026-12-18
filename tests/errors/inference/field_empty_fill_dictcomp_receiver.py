# error: cannot infer the type of field 'xs', an empty list so far, where it is read here before code that fills it
# A field given [] read before its only fill, in a dict comprehension whose variable o is the
# fill's object (it once reported o as not defined); CPython prints [], then [3] 1 (#118)
class B:
    def __init__(self) -> None:
        self.xs = []


def run(bs: list["B"]) -> None:
    print(bs[0].xs)
    d = {id(o): o.xs.append(3) for o in bs}
    print(bs[0].xs, len(d))


run([B()])
