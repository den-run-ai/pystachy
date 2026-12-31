def pick(i):
    return "abc" if i else 1.5

for i in (0, 1):
    v = pick(i)
    try:
        print(f"{v:.2f}")
    except ValueError as e:
        print("ValueError", e)
