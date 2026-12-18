# A chain of calls on a field that held [] until its fill: typing each call's receiver does not
# compile the receivers before it again (20 calls: twice the work per call would not finish)
class B:
    def __init__(self) -> None:
        self.xs = []


b = B()
for i in range(20):
    b.xs.append(b)
print(b.xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop().xs.pop() is b, len(b.xs))
