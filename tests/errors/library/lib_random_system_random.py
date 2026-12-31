# error: module 'random' has no attribute 'SystemRandom'
# lib/random makes no SystemRandom (lib/README.md), although os.urandom() exists, as Pystachy
# compiles no subclass of Random
import random

print(random.SystemRandom().random())
