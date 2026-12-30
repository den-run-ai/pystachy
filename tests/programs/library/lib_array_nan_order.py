# array comparisons with NaN (lib/_pystachy_array.py, after Modules/arraymodule.c's
# array_richcompare): <, <=, > and >= apply to the first two items that are not equal, so that a
# NaN's unordered pair gives False for each, whether it comes first or last, for the 'd' and 'f'
# codes and an array against itself; equal prefixes compare by length, -0.0 equals 0.0, and an
# integer array against a float one compares its items as numbers, as CPython does
from array import array

nan = float('nan')
inf = float('inf')


def show(x: array, y: array) -> None:
    print(x < y, x <= y, x > y, x >= y, x == y, x != y)


for code in ['d', 'f']:
    a = array(code, [nan])
    b = array(code, [1.0])
    show(a, b)
    show(b, a)
    show(a, a)
    show(array(code, [1.0, 2.0, nan]), array(code, [1.0, 2.0, 3.0]))
    show(array(code, [1.0, nan]), array(code, [1.0, nan]))
    show(array(code, [1.0, 2.0]), array(code, [1.0, 2.0, nan]))
    show(array(code, [1.0, 2.0, nan]), array(code, [1.0, 2.0]))
    show(array(code, [1.0, 5.0, nan]), array(code, [1.0, 2.0, 3.0]))
    show(array(code, [nan, 1.0]), array(code, [nan]))
    show(array(code, [-0.0]), array(code, [0.0, 1.0]))
    show(array(code, [-0.0, 1.0]), array(code, [0.0, 1.0]))
    show(array(code, [inf, 2.0]), array(code, [inf]))
    show(array(code), array(code, [nan]))

show(array('i', [1]), array('d', [nan]))
show(array('d', [nan]), array('i', [1]))
show(array('i', [1, 2]), array('d', [1.0, 2.5]))
show(array('i', [1, 3]), array('i', [1, 2, 9]))
show(array('i', [1, 2]), array('i', [1, 2, 0]))
show(array('i', [1, 2]), array('i', [1, 2]))
c = array('d', [1.0, nan])
print(c == c, c != c, c < c, c <= c, c > c, c >= c)
print(sorted([array('d', [2.0]), array('d', [1.0]), array('d', [1.0, 0.5])]))
