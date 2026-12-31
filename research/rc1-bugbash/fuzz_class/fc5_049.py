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
b1.x += 2
show("0")
s2.x += 7
show("1")
Base.x += 3
show("2")
Sub.y += "z"
show("3")
s1.y = "k"
show("4")
Sub.y = "u"
show("5")
b2.bump()
show("6")
Sub.y = "v"
show("7")
b1.x += 3
show("8")
