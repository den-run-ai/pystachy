# error: parameter 'code' of E.__init__() needs a type annotation: it is passed str here and int at
# (one class: an int and a str for one parameter of an exception class's __init__ have no one type)
class E(Exception):
    def __init__(self, code):
        self.code = code


try:
    raise E(1)
except E as e:
    print(e.code)
try:
    raise E("x")
except E as e:
    print(e.code)
