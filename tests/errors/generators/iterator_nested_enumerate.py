# error: enumerate() cannot be nested in enumerate() here
for k, ab in enumerate(enumerate([1, 2])):
    print(k, ab)
