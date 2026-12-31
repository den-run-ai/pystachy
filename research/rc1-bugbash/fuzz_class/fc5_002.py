class Base:
    x = 0
    y = "a"
    def get_x(self) -> int:
        return self.x
    def bump(self) -> None:
        self.x += 1
    @classmethod
    def cls_x(cls) -> int:
        return cls.x


class Sub(Base):
    y = "b"
    def get_y(self) -> str:
        return self.y


b1 = Base()
b2 = Base()
s1 = Sub()
s2 = Sub()


def show(tag: str) -> None:
    print(tag, Base.x, Sub.x, b1.x, b2.x, s1.x, s2.x, Base.y, Sub.y, b1.y, s1.y, s2.y,
          b1.get_x(), s1.get_x(), s2.get_y(), Base.cls_x(), Sub.cls_x())


show("start")
Base.x += 3
show("0")
s1.x = 161
show("1")
b2.x = 161
show("2")
s2.y = "k"
show("3")
Base.x = 11
show("4")
Base.x = 42
show("5")
s2.x = 102
show("6")
s2.x += 6
show("7")
b1.bump()
show("8")
b1.y = "m"
show("9")
Base.y = "q"
show("10")
Base.x += 2
show("11")
s1.y = "m"
show("12")
