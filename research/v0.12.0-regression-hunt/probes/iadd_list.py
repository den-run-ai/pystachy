class Stack(list[int]):
    pass


xs = [[1]]
xs.append(Stack([4]))
s = xs[1]
xs[1] += [6]
xs[1] *= 2
print(type(xs[1]).__name__, xs[1] is s, s)
