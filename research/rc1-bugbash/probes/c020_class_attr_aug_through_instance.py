class Counter:
    total = 0

c = Counter()
c.total += 5
print(c.total, Counter.total)
