# A method of a class template, compiled while a field has been given only None, reads the field
# in the branch of a test that it is not None; a store compiled later gives the field a list,
# which that read then sees, as CPython's does (#2283). (The class is a template for its
# __init__'s unannotated parameter, and its special method compiles is_active() before anything
# compiles prepare(); none_field_template_*.py read the field after `if ... is None: raise`.)
class TS:
    def __init__(self, graph=None):
        self._node2info = {}
        self._ready_nodes = None
        if graph is not None:
            for node in graph:
                self._node2info[node] = 0

    def prepare(self):
        self._ready_nodes = [i for i in self._node2info]

    def is_active(self):
        if self._ready_nodes is not None:
            return len(self._ready_nodes) > 0
        raise ValueError("prepare() first")

    def __bool__(self):
        return self.is_active()


ts = TS([2, 9])
ts.prepare()
print(ts._ready_nodes, ts.is_active())
