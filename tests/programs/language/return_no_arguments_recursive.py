# A function without parameters that calls itself, dropping the result, before its return gives
# a type: that return, 1, gives what it returns.
remaining = 1


def recursive():
    global remaining
    if remaining > 0:
        remaining -= 1
        recursive()
    return 1


print(recursive())
