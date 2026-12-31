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
Sub.y = "w"
show("0")
Sub.y += "y"
show("1")
s2.bump()
show("2")
Base.y = "r"
show("3")
Sub.y += "y"
show("4")
Sub.y += "y"
show("5")
Base.x = 15
show("6")
Sub.y += "y"
show("7")
Sub.y += "x"
show("8")
b1.y = "k"
show("9")
b1.y = "l"
show("10")
Base.x = 45
show("11")
Base.y = "s"
show("12")
Base.x = 25
show("13")
