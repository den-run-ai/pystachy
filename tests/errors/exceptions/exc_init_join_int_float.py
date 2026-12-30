# error: parameter 'v' of E.__init__() needs a type annotation: it is passed float here and int at
# (an int stays an int in CPython: no float parameter takes it without an annotation)
class E(Exception):
    def __init__(self, v):
        self.v = v


for x in [E(1), E(2.5)]:
    print(x.v, x.args)
