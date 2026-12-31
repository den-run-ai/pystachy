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
Sub.y = "u"
show("0")
Base.y = "r"
show("1")
b2.x = 169
show("2")
Sub.y = "u"
show("3")
Sub.y = "w"
show("4")
Sub.y += "x"
show("5")
s2.x = 121
show("6")
Base.y = "r"
show("7")
Base.x += 3
show("8")
Sub.y += "z"
show("9")
Base.x = 33
show("10")
