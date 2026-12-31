class TagSet(set):
    def matches(self, *wanted):
        return all(w in self for w in wanted)

class Doc:
    def __init__(self, title, tags):
        self.title = title
        self.tags = TagSet(tags)

docs = [Doc("a", ["py", "web"]), Doc("b", ["py"]), Doc("c", ["web", "js"])]
print([d.title for d in docs if d.tags.matches("py")])
print([d.title for d in docs if d.tags.matches("web", "js")])
print(sorted(set().union(*[d.tags for d in docs])))
