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
s1.y = "l"
show("0")
b1.x += 1
show("1")
s2.y = "m"
show("2")
Sub.y = "t"
show("3")
s2.y = "k"
show("4")
Base.x += 3
show("5")
Sub.y = "t"
show("6")
s1.x += 2
show("7")
Base.y = "q"
show("8")
b1.bump()
show("9")
Base.x = 22
show("10")
Base.x = 14
show("11")
Sub.y = "w"
show("12")
b2.bump()
show("13")
Base.x += 4
show("14")
