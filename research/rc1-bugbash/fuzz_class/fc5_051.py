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
Base.y = "s"
show("0")
Base.x += 3
show("1")
Sub.y += "z"
show("2")
b1.x = 169
show("3")
b1.x += 4
show("4")
Base.x = 16
show("5")
s2.y = "l"
show("6")
s1.x += 6
show("7")
Base.x = 13
show("8")
Base.y = "s"
show("9")
Sub.y += "y"
show("10")
b2.x = 137
show("11")
Sub.y = "t"
show("12")
Base.x = 26
show("13")
Base.y = "r"
show("14")
