def walk(n, out):
    if n == 0:
        return None
    out.append(n)
    return walk(n - 1, out)

o = []
print(walk(3, o), o)
