from functools import reduce, partial

def power(base: int, exp: int) -> int:
    return base ** exp

sq = partial(power, exp=2)
print(reduce(lambda a, b: a * b, [1, 2, 3, 4]), sq(7), list(map(sq, range(4))))
