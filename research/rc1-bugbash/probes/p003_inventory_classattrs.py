class Item:
    tax = 0.2
    count = 0
    def __init__(self, name, price):
        self.name = name
        self.price = price
        Item.count += 1
    def total(self):
        return round(self.price * (1 + self.tax), 2)

class Food(Item):
    tax = 0.05

items = [Item("pen", 2.5), Food("bread", 3), Item("lamp", 20)]
print([i.total() for i in items], Item.count)
Item.tax = 0.25
print([i.total() for i in items])
