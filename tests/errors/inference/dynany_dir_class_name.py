# error: dir() of a type[Point] is not supported (#486)
# pystachy: dynamic-any
# dir() of a class the program names stays rejected, as in typed code, though a dynamic module
# holds the class object as an Any value


class Point:
    def __init__(self) -> None:
        self.x = 1


print(dir(Point))
