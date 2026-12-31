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
Sub.y += "z"
show("0")
b1.x += 5
show("1")
Base.x += 4
show("2")
Sub.y += "y"
show("3")
s1.y = "l"
show("4")
Base.x = 43
show("5")
s2.x = 159
show("6")
b2.bump()
show("7")
Sub.y = "v"
show("8")
b2.x = 158
show("9")
Base.x += 2
show("10")
b1.x = 181
show("11")
s2.bump()
show("12")
s2.x += 3
show("13")
Sub.y = "u"
show("14")
