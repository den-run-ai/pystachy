class Widget:
    made = 0
    def __init__(self) -> None:
        type(self).made += 1

class Gadget(Widget):
    pass

Widget(); Gadget(); Gadget()
print(Widget.made, Gadget.made)
