# error: 'list[int]' has no method '__hash__'
# (a list's __hash__ is None: CPython reports that None is not callable)
print([1].__hash__())
