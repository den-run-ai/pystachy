# error: reversed() cannot be nested in enumerate() here
for k, x in enumerate(reversed([1, 2])):
    print(k, x)
