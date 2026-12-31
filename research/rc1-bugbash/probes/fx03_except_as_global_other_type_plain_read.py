x = 1

def h():
    try:
        raise ValueError("v")
    except ValueError as e:
        return str(e)

print(h(), x)
