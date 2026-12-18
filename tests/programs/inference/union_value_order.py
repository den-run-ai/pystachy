# Lists of a closed value union order item by item, as CPython's do: numbers by value, strs and
# lists as they order, and CPython's TypeError at the first pair with no ordering


def show(a: list[int | str], b: list[int | str]) -> None:
    try:
        print(a < b, a <= b, a > b, a >= b)
    except TypeError as e:
        print("TypeError", e)


show([1, "a"], [1, "b"])
show([1, 2], [1, 2])
show([1, 2], [1, "x"])
show(["x"], [1])
show([], ["a"])
show([1, "a", 3], [1, "a"])
show([1, "a"], [2, 1])
rows: list[list[int | str]] = [[2, "b"], [1, "z"], [2, "a"]]
print(sorted(rows), max(rows), min(rows))

nums: list[list[bool | float | str]] = [[True, 1.5], [True, 2.0], [False, "a"]]
print(nums[0] < nums[1], nums[2] < nums[0], sorted(nums))

opt: list[int | str | None] = [1, None]
try:
    print(opt < [1, 2])
except TypeError as e:
    print("TypeError", e)
try:
    print(opt < [1, None])
except TypeError as e:
    print("TypeError", e)
print(opt < [2, None], opt == [1, None])

maps: list[int | dict[str, int]] = [{"a": 1}]
others: list[list[int | dict[str, int]]] = [[{"a": 2}], [1], [{"a": 1}, 2]]
for other in others:
    try:
        print(maps < other)
    except TypeError as e:
        print("TypeError", e)

nested: list[int | list[int]] = [1, [2, 3]]
more: list[int | list[int]] = [1, [2, 4]]
less: list[int | list[int]] = [1, [2]]
flat: list[int | list[int]] = [1, 2]
print(nested < more, nested > less, sorted([more, nested, flat[:1]]))
try:
    print(nested < flat)
except TypeError as e:
    print("TypeError", e)

values: list[int | float | str] = [3, 1.5, 2]
print(sum(values[:3]), max(values), min(values), sorted(values))
values.append("x")
try:
    print(sum(values))
except TypeError as e:
    print("TypeError", e)
try:
    print(max(values))
except TypeError as e:
    print("TypeError", e)
