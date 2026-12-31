mat = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
print(list(zip(*mat)), [sum(col) for col in zip(*mat)])
ragged = [[1, 2], [3]]
print(list(zip(*ragged)))
