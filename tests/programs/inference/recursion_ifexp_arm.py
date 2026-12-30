# One return whose conditional expression has a recursive arm and one that does not: the other
# arm gives what the function returns.
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


def sum_digits(n):
    return sum_digits(n // 10) + n % 10 if n >= 10 else n


print(fib(20), sum_digits(12345))
