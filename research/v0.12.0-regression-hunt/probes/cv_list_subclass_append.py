class L(list[int]):
    pass
l = L()
ap = l.append
ap(1); ap(2)
ex = l.extend
ex([3])
print(l, len(l), type(l).__name__)
s = "Hello"
low = s.lower
print(low(), s.upper())
