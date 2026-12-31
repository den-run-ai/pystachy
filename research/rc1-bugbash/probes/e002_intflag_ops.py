from enum import IntFlag

class Perm(IntFlag):
    R = 4
    W = 2
    X = 1

p = Perm.R | Perm.W
print(p, Perm.W in p, Perm.X in p, int(p), p & Perm.W, bool(p & Perm.X))
