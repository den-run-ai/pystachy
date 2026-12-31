# error: unpacking a list[int] into the arguments of __main__.total() is not supported: its *xs takes promoting int items, not 64-bit int; a tuple of run-time length cannot hold promoting ints; pass the list itself as one argument
# pystachy: python-int
# With promoting ints, an *args: int takes promoting ints, which no runtime-length tuple holds
def total(*xs: int) -> int:
    return sum(xs)


ys = [1, 2]
print(total(*ys))
