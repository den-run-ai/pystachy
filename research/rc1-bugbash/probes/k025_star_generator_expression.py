def total(a, b, c):
    return a * b * c

print(total(*(i + 1 for i in range(3))))
print(*(x * x for x in range(4)))
