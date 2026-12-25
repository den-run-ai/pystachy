# error: expected list[Any], got list[int]
# pystachy: dynamic-any
# A bare list annotation is list[Any] in this module, and a list of typed items is no list of Any
# items: both would share one object (docs/dynamic-any.md, "The typed/dynamic contract").
def size(items: list) -> int:
    return len(items)


numbers = [1, 2, 3]
print(size(numbers))
