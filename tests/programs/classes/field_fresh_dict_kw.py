# Empty dict and list arguments given by keyword, in another order than the parameters.
class Graph:
    def __init__(self, name, edges, order):
        self.name = name
        self.edges = edges
        self.order = order


g = Graph(order=[], edges={}, name="g")
g.edges["a"] = 1
g.edges["b"] = 2
g.order.append("b")
g.order.append("a")
print(g.name, g.edges, g.order, [g.edges[k] for k in g.order])
h = Graph("h", {}, [])
h.edges["c"] = 3
print(h.edges, g.edges is not h.edges)
