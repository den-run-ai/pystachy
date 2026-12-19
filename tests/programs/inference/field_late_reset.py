# Fields that a method other than __init__ assigns first: reset(), which __init__ calls, gives
# a class template's specialization its score, an empty list that a later method fills, and a
# field first None, then an object.


class Move:
    def __init__(self, pos):
        self.pos = pos


class Game:
    def __init__(self, n):
        self.n = n
        self.reset()

    def reset(self):
        self.score = 0
        self.moves = []
        self.last = None

    def play(self, k):
        self.score += k
        self.moves.append(k)
        self.last = Move(k)


g = Game(3)
g.play(2)
g.play(5)
print(g.n, g.score, g.moves, g.last.pos if g.last is not None else -1)
g.reset()
print(g.score, g.moves, g.last is None)
