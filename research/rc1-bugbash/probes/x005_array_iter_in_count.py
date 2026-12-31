import array
a = array.array("l", [5, 3, 5, 1])
print(5 in a, 7 in a, a.count(5), [x * 2 for x in a], list(reversed(a)))
try:
    a.index(9)
except ValueError as e:
    print("ValueError", e)
