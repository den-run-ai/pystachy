# error: its items have different types
# heapq.merge() of inputs of different types (a list and a tuple) is a compile-time error, as its
# inputs are a tuple that is iterated: give them one type (tuple(xs), list(ys)), where CPython
# merges them
import heapq

print(list(heapq.merge([1, 3], (2, 4))))
