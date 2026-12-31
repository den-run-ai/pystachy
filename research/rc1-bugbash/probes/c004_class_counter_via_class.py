class Widget:
    made = 0
    def __init__(self) -> None:
        Widget.made += 1
        self.id = Widget.made

ws = [Widget() for _ in range(3)]
print([w.id for w in ws], Widget.made)
