# error: parameter 'v' of E.__init__() needs a type annotation: it is passed float here and int at
# (a call that leaves the argument out passes the default, an int)
class E(Exception):
    def __init__(self, v=0):
        self.v = v


print(E().v, E(1.5).v)
