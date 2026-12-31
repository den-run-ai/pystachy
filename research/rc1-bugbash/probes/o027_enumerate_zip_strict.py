a = [1, 2, 3]
b = "xyz"
print(list(enumerate(b, 1)), dict(zip(b, a)))
try:
    list(zip(a, [1], strict=True))
except ValueError as e:
    print("ValueError")
