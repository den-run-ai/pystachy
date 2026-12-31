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
Base.x = 2
show("0")
b2.x = 187
show("1")
Base.x = 26
show("2")
s1.bump()
show("3")
Base.x += 4
show("4")
Sub.y += "x"
show("5")
Base.x += 4
show("6")
b2.x = 143
show("7")
b2.bump()
show("8")
Sub.y += "y"
show("9")
Base.x += 1
show("10")
Sub.y += "y"
show("11")
b1.x = 166
show("12")
b1.bump()
show("13")
