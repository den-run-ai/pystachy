calls = []
def chk(x: int) -> bool:
    calls.append(x)
    return x > 2

print(any(chk(x) for x in [1, 3, 5]), calls)
calls.clear()
print(all(chk(x) for x in [3, 1, 5]), calls)
