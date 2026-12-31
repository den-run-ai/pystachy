import heapq
a = sorted(["Banana", "apple", "Cherry"], key=str.lower)
b = sorted(["date", "Elder"], key=str.lower)
print(list(heapq.merge(a, b, key=str.lower)))
