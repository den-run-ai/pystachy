import itertools
print(list(itertools.accumulate([1, 2, 3, 4])))
print(list(itertools.combinations("abc", 2)))
print([list(g) for k, g in itertools.groupby("aabbbc")])
print(list(itertools.islice(itertools.count(5, 3), 4)))
print(list(itertools.chain.from_iterable([[1], [2, 3]])))
