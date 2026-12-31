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
s2.y = "m"
show("0")
Sub.y = "v"
show("1")
s1.bump()
show("2")
Base.x += 3
show("3")
Base.y = "s"
show("4")
Base.x = 4
show("5")
Base.x += 3
show("6")
b2.x += 7
show("7")
Sub.y = "v"
show("8")
Base.x += 3
show("9")
Base.x += 1
show("10")
b1.y = "m"
show("11")
Base.x += 3
show("12")
Sub.y = "w"
show("13")
