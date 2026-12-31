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
s1.y = "m"
show("0")
s1.y = "m"
show("1")
s2.x += 3
show("2")
s2.bump()
show("3")
s2.x += 1
show("4")
Sub.y = "w"
show("5")
Sub.y += "x"
show("6")
b1.x += 8
show("7")
Sub.y = "t"
show("8")
b1.x = 110
show("9")
s2.x = 122
show("10")
s1.x = 198
show("11")
Base.x = 14
show("12")
