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
Sub.y = "w"
show("0")
Base.x = 10
show("1")
s1.y = "k"
show("2")
Sub.y += "y"
show("3")
s2.y = "l"
show("4")
b1.x += 1
show("5")
Base.y = "r"
show("6")
Sub.y += "z"
show("7")
s1.x = 193
show("8")
b1.x += 8
show("9")
s1.x = 187
show("10")
Base.y = "p"
show("11")
