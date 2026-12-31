def matrix(n):
    m = {}
    for i in range(n):
        m[i] = {}
        for j in range(n):
            m[i][j] = i * j
    return m

print(matrix(3))
