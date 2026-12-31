def first_even(xs: list[int]) -> int | None:
    found = None
    for x in xs:
        if found is None and x % 2 == 0:
            found = x
    return found

r = first_even([1, 3, 4, 6])
print(r, first_even([1]))
if r is not None:
    print(r + 1)
