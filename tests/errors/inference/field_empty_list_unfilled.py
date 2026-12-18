# error: cannot infer the type of field 'xs', an empty list so far, where it is read here before code that fills it
# A field given [] that no code the program compiles fills before this read has no type yet:
# its annotation gives one (#118)
class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
for x in b.xs:
    print(x)
print(len(b.xs))
