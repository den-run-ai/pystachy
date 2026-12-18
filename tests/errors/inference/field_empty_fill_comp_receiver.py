# error: cannot infer the type of field 'xs', an empty list so far, where it is read here before code that fills it
# A field given [] read before its only fill, in a list comprehension whose variable other is the
# fill's object: nothing outside the comprehension types other (it once reported other as not
# defined); CPython prints [] and [1] (#118)
class B:
    def __init__(self) -> None:
        self.xs = []


def run(bs: list["B"]) -> None:
    print(bs[0].xs)
    [other.xs.append(1) for other in bs]
    print(bs[0].xs)


run([B()])
