# error: int_for_float_default_accumulate.py:5: error: expected int, got float (compiling total(list[float], int) for the call at tests/errors/numbers/int_for_float_default_accumulate.py:9, which leaves out the float parameter start,
# start's default, an int, compiles total() for an int start, which then takes a float: the message names the default (CPython: 0 4.0)
def total(xs: list[float], start: float = 0) -> float:
    for x in xs:
        start += x
    return start


print(repr(total([])), repr(total([1.5, 2.5])))
