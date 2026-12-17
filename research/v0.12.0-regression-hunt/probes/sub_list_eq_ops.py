class L(list[int]):
    pass
a = L([1, 2])
print(a + [3], [0] + a, a * 2, a[::-1], a[0:1], type(a[0:1]).__name__, type(a + [3]).__name__)
print([a] == [[1, 2]], ([1, 2] in [a]), [a, a].count([1, 2]), (a,) == ([1, 2],))
a.append(3); a.extend([4]); a.insert(0, 0)
print(a, len(a), a.pop(), a)
