class Base:
    val = 1

class Sub(Base):
    pass

s = Sub()
Base.val = 2
print(s.val, Sub.val)
s.val = 3
Base.val = 4
print(s.val, Sub.val, Sub().val)
