class Base:
    tag = "base"
    count = 0

class Sub(Base):
    pass

class Sub2(Base):
    tag = "sub2"

print(Sub.tag, Sub2.tag)
Base.tag = "changed"
print(Sub.tag, Sub2.tag, Sub().tag)
Sub.count += 1
print(Base.count, Sub.count)
