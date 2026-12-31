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
Base.x += 1
show("1")
Sub.y = "u"
show("2")
Base.x += 1
show("3")
b2.x = 147
show("4")
Base.x += 4
show("5")
b2.x = 191
show("6")
b1.x += 6
show("7")
Base.x += 1
show("8")
Sub.y = "u"
show("9")
s1.x = 122
show("10")
s2.y = "m"
show("11")
Base.x += 2
show("12")
s2.bump()
show("13")
