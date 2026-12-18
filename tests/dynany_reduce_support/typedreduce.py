# A module that compiles Any statically: math.fsum() and math.prod() given an opted-in
# caller's Any items
import math


def total(data):
    return math.fsum(data)


def product(data):
    return math.prod(data)


def product_from(data, start):
    return math.prod(data, start=start)
