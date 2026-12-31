x = "outer"
ys = [x for x in range(3)]
print(x, ys)
z = [[i * j for j in range(3)] for i in range(2)]
print(z)
print({k: v for k, v in zip("ab", range(2))})
