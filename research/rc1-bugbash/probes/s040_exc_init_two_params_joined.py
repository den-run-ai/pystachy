class Err(Exception):
    def __init__(self, a, b=None):
        super().__init__(a)
        self.a = a
        self.b = b

for args in [(1,), ("x", 2)]:
    try:
        raise Err(*args)
    except Err as e:
        print(e.a, e.b, e.args)
