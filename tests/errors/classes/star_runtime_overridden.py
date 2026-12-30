# error: unpacking a list[int] into the arguments of __main__.Base.m() is not supported: a class deriving from Base defines its own m(), whose parameters may differ
# A pack whose length only the run time knows binds by the parameters of the method its object's
# type names; a derived class's own m() may take other ones (CPython calls Sub.m(1, 2) here)
class Base:
    def m(self, a):
        return a


class Sub(Base):
    def m(self, a, b=0):
        return a + b


xs = [1, 2]
for o in [Base(), Sub()]:
    try:
        print(o.m(*xs))
    except TypeError as e:
        print("TypeError:", e)
