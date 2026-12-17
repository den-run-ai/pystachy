class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
alias = b.xs
alias.append("hello")
print(b.xs)
