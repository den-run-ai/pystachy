# error: a generator expression that assigns 'last' with := is not supported where a() may read 'last' before it is assigned: assign 'last' before the generator expression
def a(xs: list[int]) -> int:
    last: int
    gen = ((last := i) for i in xs)
    for v in gen:
        print(v)
    return last


print(a([1, 2]))
