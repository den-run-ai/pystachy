xs = [3, 1, 4, 1, 5, 9, 2, 6]
xs.sort()
xs.reverse()
print(xs, xs.index(4), xs.count(1))
xs.remove(1)
print(xs.pop(0), xs, xs.copy() == xs, xs * 0)
