# heapq.merge() (CPython's module, adapted: lib/heapq.py) of sorted lists, tuples, generators and
# iterators of one type: merged lazily, ties broken by the order of the inputs, also with key=
# and reverse=, empty and exhausted inputs, and the order in which it reads each input
import heapq


def numbers(name: str, values: list[int]):
    for v in values:
        print('read', name, v)
        yield v


print(list(heapq.merge([1, 3, 5, 7], [0, 2, 4, 8], [5, 10, 15, 20], [25])))
print(list(heapq.merge([5, 3, 1], [4, 2], reverse=True)), list(heapq.merge((1, 4), (2, 3))))
print(list(heapq.merge(['dog', 'horse'], ['cat', 'fish', 'kangaroo'], key=len)))
print(list(heapq.merge(['dd', 'b'], ['ccc', 'a'], key=len, reverse=True)))
print(list(heapq.merge([(1, 'b'), (2, 'a')], [(1, 'a')])), list(heapq.merge('ace', 'bd')))
empty: list[int] = []
print(list(heapq.merge(empty, [3], empty)), list(heapq.merge(empty, empty)))
g = heapq.merge(numbers('a', [1, 4]), numbers('b', [2, 3]))
print('made')
print(next(g), next(g))
print(list(g))
print(list(heapq.merge(iter([1, 1]), iter([1, 2]), key=lambda v: -v, reverse=True)))
