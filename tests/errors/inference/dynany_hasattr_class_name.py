# error: hasattr() of a type[Point] with a name only the run time knows is not supported (#489)
# pystachy: dynamic-any
# hasattr() of a class the program names, with a run-time name, stays rejected, as in typed code,
# though a dynamic module holds the class object as an Any value


class Point:
    k = 7


def names() -> list[str]:
    return ["k"]


for n in names():
    print(hasattr(Point, n))
