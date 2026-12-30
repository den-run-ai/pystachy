# max(*xs) and min(*xs) of a list whose length only the run time knows: of two or more items the
# largest (smallest) item, also by key; of one item, that item's own items (a str's characters),
# and CPython's TypeError of none, or of one number
xs = [4, 9, 2, 7]
print(max(*xs), min(*xs))
words = ["pear", "fig", "banana"]
print(max(*words, key=len), min(*words, key=len))
print(max(*words[:1]), min(*words[:1]))
print(max(*range(5)), min(*"hello"))
for n in [0, 1]:
    try:
        print(max(*xs[:n]))
    except TypeError as e:
        print("TypeError:", e)
    try:
        print(min(*words[:0], key=len))
    except TypeError as e:
        print("TypeError:", e)
