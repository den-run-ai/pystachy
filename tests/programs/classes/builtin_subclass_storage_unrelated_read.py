# A list subclass stored in one list[list[int]] (contaminate) must not change what an
# unrelated list[list[int]] gives code that wants a list[int] (first's return): the same
# list object, as CPython reads it
class S(list[int]):
    pass


def contaminate(a: list[list[int]]) -> None:
    a.append(S())


def first(a: list[list[int]]) -> list[int]:
    return a[0]


other: list[list[int]] = [[1]]
contaminate(other)

v: list[int] = [42]
ordinary: list[list[int]] = [v]

result = first(ordinary)
result.append(43)
print(result is v, v[0], v[1], len(other))
