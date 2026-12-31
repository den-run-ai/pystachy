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
s1.x = 158
show("0")
Sub.y = "u"
show("1")
Base.x = 7
show("2")
Base.x = 31
show("3")
Sub.y = "t"
show("4")
s1.bump()
show("5")
Sub.y += "x"
show("6")
s1.y = "l"
show("7")
Base.x += 4
show("8")
