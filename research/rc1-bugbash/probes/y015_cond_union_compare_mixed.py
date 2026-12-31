def pick(i):
    return i if i % 2 else str(i)

a = pick(1)
b = pick(2)
print(a == b, a != b)
try:
    print(a < b)
except TypeError as e:
    print("TypeError", e)
