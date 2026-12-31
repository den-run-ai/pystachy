data = [1, 2]
try:
    raise ValueError(data)
except ValueError as e:
    print(e.args[0] is data, e.args[0])
    e.args[0].append(3)
print(data)
