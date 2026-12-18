# error: sequence_tuple_argument_list.py:8: error: expected list[int], got tuple[int,int]
# CPython prints 2: only a parameter annotated Sequence[T] takes a tuple, and this one is a list
def size(xs: list[int]) -> int:
    return len(xs)


print(size([1, 2]))
print(size((1, 2)))
