# error: parameter 'v' of '__init__' needs a type annotation
# (twelve classes deep: more passes than joins may take, one base typed by each)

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


class E6(E5):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w6 = w


class E7(E6):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w7 = w


class E8(E7):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w8 = w


class E9(E8):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w9 = w


class E10(E9):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w10 = w


class E11(E10):
    def __init__(self, v, w):
        super().__init__(v, w)
        self.w11 = w


try:
    raise E11(12, 'w')
except E0 as e:
    print(type(e).__name__, e.v, e.args)
