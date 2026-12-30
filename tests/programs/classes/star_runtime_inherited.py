# A pack whose length only the run time knows, into an inherited method that no class deriving
# from the object's class overrides (a sibling class may): its parameters bind the items, as a
# bound method's do
class Base:
    def area(self, w, h):
        return w * h


class Square(Base):
    pass


class Other(Base):
    def area(self, w, h=1):
        return w + h


dims = [4, 5]
s = Square()
print(s.area(*dims), Square().area(*dims[::-1]))
bound = s.area
print(bound(*dims))
try:
    print(s.area(*dims, *dims))
except TypeError as e:
    print("TypeError:", e)
print(Other().area(4))
