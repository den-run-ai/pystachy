# A dict whose first fill stores an empty list (d[k] = []) takes its type from the later fill
# of that item, d[k].append(v), also where a membership test reads it first.
def group(words):
    groups = {}
    for w in words:
        k = w[0]
        if k not in groups:
            groups[k] = []
        groups[k].append(w)
    return groups


print(group(["apple", "avocado", "banana", "cherry", "blueberry"]))
print(group(["kiwi"]))
