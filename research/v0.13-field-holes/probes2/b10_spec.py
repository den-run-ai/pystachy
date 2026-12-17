class B:
    def __init__(self):
        self.d = {}


def put(b, key, value):
    b.d[key] = value


a = B()
b = B()
put(a, 1.5, 10)
put(b, 9007199254740992, 20)
put(b, 9007199254740993, 30)
print(len(a.d))
print(len(b.d))
