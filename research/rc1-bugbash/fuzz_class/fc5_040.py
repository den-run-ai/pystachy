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
Base.x = 21
show("0")
Base.y = "q"
show("1")
Base.x = 42
show("2")
s1.y = "m"
show("3")
b1.y = "l"
show("4")
Sub.y = "t"
show("5")
b1.x = 101
show("6")
Base.y = "s"
show("7")
Base.x += 3
show("8")
Base.y = "r"
show("9")
b2.x = 119
show("10")
Sub.y += "z"
show("11")
b1.x += 5
show("12")
Base.x += 1
show("13")
