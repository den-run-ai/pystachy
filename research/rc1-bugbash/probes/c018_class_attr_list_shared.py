class Registry:
    items = []
    def register(self, x: int) -> None:
        self.items.append(x)

a = Registry(); b = Registry()
a.register(1); b.register(2)
print(Registry.items, a.items is b.items)
