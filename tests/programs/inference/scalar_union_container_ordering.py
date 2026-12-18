# Lists of int | str items order by their items' members, as CPython's lists do
def less(a: list[int | str], b: list[int | str]) -> bool:
    return a < b

print(less([1], [2]))
