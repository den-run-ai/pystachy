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
Base.y = "q"
show("0")
Base.x += 3
show("1")
s2.bump()
show("2")
Base.y = "r"
show("3")
Base.x += 3
show("4")
Base.y = "r"
show("5")
Sub.y = "t"
show("6")
b1.y = "l"
show("7")
s1.x = 107
show("8")
Base.x = 38
show("9")
s1.y = "k"
show("10")
