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
s2.x += 7
show("0")
b1.x += 1
show("1")
Sub.y = "u"
show("2")
b1.y = "l"
show("3")
b1.x += 5
show("4")
s2.y = "k"
show("5")
Base.x = 5
show("6")
s2.bump()
show("7")
Base.x = 8
show("8")
Base.x = 21
show("9")
s2.bump()
show("10")
b1.bump()
show("11")
