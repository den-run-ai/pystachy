def binary(n):
    if n > 1:
        return binary(n // 2) + str(n % 2)
    return str(n)

print(binary(10), binary(1), binary(255))
