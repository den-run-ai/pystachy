from collections import Counter

c = Counter(a=3, b=1)
c.update("aab")
print(sorted(c.items()), c.most_common(1))
