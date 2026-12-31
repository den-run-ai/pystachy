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
b1.y = "l"
show("0")
s1.bump()
show("1")
Base.y = "q"
show("2")
b1.x += 8
show("3")
Sub.y = "t"
show("4")
b2.bump()
show("5")
Sub.y += "x"
show("6")
s2.y = "k"
show("7")
Base.x = 40
show("8")
Sub.y = "v"
show("9")
b1.x = 109
show("10")
s1.bump()
show("11")
