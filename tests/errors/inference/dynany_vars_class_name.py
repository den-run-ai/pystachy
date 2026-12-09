# error: vars() argument must have __dict__ attribute: of a type[Point], it is not supported (#486)
# pystachy: dynamic-any
# vars() of a class the program names stays rejected, as in typed code, though a dynamic module
# holds the class object as an Any value


class Point:
    k = 7


print(vars(Point))
