def area(w, h, scale=1):
    return w * h * scale

sizes = [[2, 3], [4, 5, 10]]
print([area(*s) for s in sizes])
