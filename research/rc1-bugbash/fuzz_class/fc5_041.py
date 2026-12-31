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
s1.x = 147
show("0")
s2.y = "m"
show("1")
b1.y = "m"
show("2")
Base.y = "r"
show("3")
Base.x = 29
show("4")
Base.x = 41
show("5")
b2.bump()
show("6")
Sub.y = "w"
show("7")
Base.x = -5
show("8")
Base.x = 44
show("9")
Sub.y = "w"
show("10")
Sub.y = "u"
show("11")
Sub.y += "x"
show("12")
b2.x += 1
show("13")
