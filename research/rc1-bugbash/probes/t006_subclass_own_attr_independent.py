class Base:
    n = 1

class Sub(Base):
    n = 10

Base.n = 2
print(Base.n, Sub.n, Sub().n)
Sub.n = 20
print(Base.n, Sub.n, Base().n)
