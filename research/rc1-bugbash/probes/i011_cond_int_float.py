def scale(x, big):
    return x * 2 if big else x / 2

print(scale(3, True), scale(3, False))
