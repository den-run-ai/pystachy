# A module that compiles Any statically: math.fsum() and math.prod() given an opted-in
# caller's Any items
import math


def total(data):
    return math.fsum(data)


def product(data):
    return math.prod(data)


def product_from(data, start):
    return math.prod(data, start=start)


def total_items(data):
    # (a generator expression's items: made a list before fsum() takes them, where CPython takes
    # each as it comes, so not supported for Any items: dynany_reduce_typed_genexp)
    return math.fsum(x for x in data)
