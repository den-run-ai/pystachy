def outer():
    msg = "first"
    def show():
        return msg
    a = show()
    msg = "second"
    b = show()
    return a, b

print(outer())
