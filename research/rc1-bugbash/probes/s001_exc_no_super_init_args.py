class E(Exception):
    def __init__(self, x):
        self.x = x

e = E(5)
print(e.args, str(e), e.x)
