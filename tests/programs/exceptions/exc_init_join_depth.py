# A chain of exception classes without annotations, each __init__ passing its base's: each pass
# types one more base from its subclass's super().__init__(...), within the passes joins take

class E0(Exception):
    def __init__(self, v):
        super().__init__(v)
        self.v = v


class E1(E0):
    def __init__(self, v, w):
        super().__init__(v)
        self.w1 = w


class E2(E1):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w2 = w


class E3(E2):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w3 = w


class E4(E3):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w4 = w


class E5(E4):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w5 = w


try:
    raise E5(6, 'w')
except E0 as e:
    print(type(e).__name__, e.v, e.args)
