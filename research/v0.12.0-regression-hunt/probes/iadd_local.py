class Stack(list[int]):
    pass


s = Stack([4])
t = s
s += [6]
s *= 2
print(type(s).__name__, s is t, t)
