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
b1.x = 171
show("0")
Sub.y += "y"
show("1")
b1.y = "m"
show("2")
Base.x += 3
show("3")
s1.x += 7
show("4")
s1.bump()
show("5")
Base.y = "p"
show("6")
b1.y = "m"
show("7")
Sub.y = "w"
show("8")
Base.x += 3
show("9")
s1.x += 7
show("10")
Base.y = "s"
show("11")
b1.x = 163
show("12")
Base.x = 31
show("13")
