# error: field_none_narrowed_list.py:19: error: unsupported call list(None)
# A method of a class template compiled while a field has been given only None reads the field as
# None under a test that narrows it so; list() of None is an error there, before a store compiled
# later gives the field a list (#2283: the program was rejected so before, as it is now)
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
        if self._ready_nodes is None:
            raise ValueError("prepare() first")
        return len(list(self._ready_nodes)) > 0

    def __bool__(self):
        return self.is_active()


ts = TS([2, 9])
ts.prepare()
print(ts._ready_nodes, ts.is_active())
