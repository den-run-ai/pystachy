def pick(i):
    return "s" if i else 2

for i in (0, 1):
    v = pick(i)
    try:
        print(v + 1)
    except TypeError as e:
        print("TypeError", e)
