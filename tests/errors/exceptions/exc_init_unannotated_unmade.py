# error: parameter 'code' of '__init__' needs a type annotation
# (no construction of the exception class is compiled, so none types the parameter: the error it had)
class E(Exception):
    def __init__(self, code):
        self.code = code


def never() -> None:
    pass


print("ok")
