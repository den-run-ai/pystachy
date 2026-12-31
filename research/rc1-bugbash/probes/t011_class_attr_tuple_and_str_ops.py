class Meta:
    tags = ("a", "b")
    name = "meta"

Meta.tags = Meta.tags + ("c",)
Meta.name = Meta.name.upper()
print(Meta.tags, Meta.name, Meta().tags[-1])
