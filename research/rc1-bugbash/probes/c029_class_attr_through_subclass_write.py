class Base:
    level = 1

class Child(Base):
    pass

Child.level = 2
print(Base.level, Child.level)
del Child.level
print(Child.level)
