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
Base.x = 49
show("0")
s1.y = "l"
show("1")
s1.x += 5
show("2")
Base.y = "r"
show("3")
s1.y = "l"
show("4")
Base.x += 2
show("5")
Sub.y = "w"
show("6")
Base.x += 4
show("7")
Sub.y = "u"
show("8")
Sub.y = "u"
show("9")
Base.x += 4
show("10")
Sub.y += "z"
show("11")
