# A function that calls itself in an operand of its only return: the arm that does not recurse, 1,
# gives what it returns.
def fact(n: int):
    return 1 if n <= 1 else n * fact(n - 1)

print(fact(5))
