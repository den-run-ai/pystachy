def search(xs: list[int], t: int) -> str:
    i = 0
    while i < len(xs):
        if xs[i] == t:
            break
        i += 1
    else:
        return "not found"
    return f"at {i}"

print(search([1, 2, 3], 2), search([1], 5))
