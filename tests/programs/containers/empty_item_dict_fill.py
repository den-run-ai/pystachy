# d[k] = {} filled by d[k][k2] = v: a dict of dicts.
def matrix(cells):
    m = {}
    for r, c, v in cells:
        if r not in m:
            m[r] = {}
        m[r][c] = v
    return m


print(matrix([(0, 1, 2.5), (0, 2, 1.0), (1, 0, 3.0)]))
