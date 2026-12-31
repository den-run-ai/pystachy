a = {1, 2, 3, 4}
b = {3, 4, 5}
print(sorted(a & b), sorted(a | b), sorted(a - b), sorted(a ^ b), a.isdisjoint({9}))
a -= {1}
a.update([10])
print(sorted(a))
