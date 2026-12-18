# A class body's quoted field annotation names an Iterable alias that its module binds to
# another module's alias (#1404). No other class of the program declares such a field.
import iterable_field_support.renamed as m


class Tags:
    names: "m.Names"

    def __init__(self, names: "m.Names") -> None:
        self.names = names

    def joined(self) -> str:
        return ",".join(self.names)


print(Tags(["a", "b"]).joined())
print(Tags(("c",)).joined(), Tags({"k": 1}).joined(), Tags("xy").joined())
