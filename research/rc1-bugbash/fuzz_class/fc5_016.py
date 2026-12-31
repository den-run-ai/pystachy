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
Sub.y += "x"
show("0")
s1.x += 4
show("1")
Sub.y += "x"
show("2")
b2.x += 5
show("3")
Sub.y += "z"
show("4")
Base.y = "q"
show("5")
s2.x = 194
show("6")
b2.bump()
show("7")
Base.y = "p"
show("8")
b1.x = 173
show("9")
