# error: a class inside a function is not supported: main() is no function that runs at most once, whose one call (outside loops, comprehensions and lambdas) the module's code or such a function makes: each run of the class statement makes a new class (and the program's getattr may reach a function by a name it computes
# getattr(o, name) of a computed name may call a function that the program also calls itself.
def main() -> None:
    class Point:
        x = 1

    name = "x"
    print(getattr(Point(), name))


main()
