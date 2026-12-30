# error: module 'secrets' has no attribute 'SystemRandom'
# secrets.SystemRandom is random's, a subclass of Random that Pystachy does not compile (CPython
# prints True); the module's functions draw from os.urandom() without it (lib/secrets.py)
import secrets

r = secrets.SystemRandom()
print(0 <= r.random() < 1)
