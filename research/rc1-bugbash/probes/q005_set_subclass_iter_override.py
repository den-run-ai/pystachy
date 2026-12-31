class S(set):
    def __iter__(self):
        return iter(sorted(super().__iter__(), reverse=True))

s = S([1, 3, 2])
print(list(s), sorted(s), len(s), 2 in s)
print(sorted(s | {9}), sorted(s & {1, 2}))
