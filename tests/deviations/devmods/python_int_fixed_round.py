# A module that does not opt in to promoting ints, whose round() gives 64-bit ints
# (tests/deviations/python_int_round_fixed.py).


def fixed_round(x: float) -> int:
    return round(x)


def fixed_places(x: int, n: int) -> int:
    return round(x, n)
