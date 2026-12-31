class Err(Exception):
    def __init__(self, a, b=None):
        super().__init__(a)

for args in [(1,), ("x", 2)]:
    print(Err(*args).args)
