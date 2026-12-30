# A function whose parameters are annotated, but not its return, that returns its own result
# before its base case: the base case's return, 1, gives what it returns.
def recursive(n: int):
    if n > 0:
        return recursive(n - 1)
    return 1

print(recursive(3))
