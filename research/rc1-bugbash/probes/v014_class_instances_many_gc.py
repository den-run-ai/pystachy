class Node:
    def __init__(self, v, nxt):
        self.v = v
        self.nxt = nxt

def chain(n):
    head = None
    for i in range(n):
        head = Node(i, head)
    total = 0
    while head is not None:
        total += head.v
        head = head.nxt
    return total

print(chain(100000))
