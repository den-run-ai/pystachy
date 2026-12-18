# error: enumerate() cannot be nested in zip() here
for ab, c in zip(enumerate([1, 2]), [3, 4]):
    print(ab, c)
