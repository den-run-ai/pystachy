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
Sub.y = "u"
show("0")
s2.bump()
show("1")
Base.y = "s"
show("2")
Base.x = 12
show("3")
s2.y = "k"
show("4")
Sub.y += "x"
show("5")
Sub.y = "w"
show("6")
s2.bump()
show("7")
Sub.y = "u"
show("8")
s1.x = 191
show("9")
Base.x = 7
show("10")
