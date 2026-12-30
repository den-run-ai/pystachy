"""Generate cryptographically strong pseudo-random numbers suitable for
managing secrets such as account authentication, tokens, and similar.

See PEP 506 for more information.
https://peps.python.org/pep-0506/

"""

# Pystachy port: no SystemRandom in __all__ (random's is not compiled: see below)
__all__ = ['choice', 'randbelow', 'randbits',
           'token_bytes', 'token_hex', 'token_urlsafe',
           'compare_digest',
           ]


import base64

from hmac import compare_digest

# Pystachy port: no random.SystemRandom, a subclass of Random, which Pystachy does not compile (nor
# has its os a urandom()): _urandom() is os.urandom(), the compiler primitive __pys_urandom, private
# to this module and tempfile's, and randbits(), _randbelow() and choice() are SystemRandom's
# getrandbits(), _randbelow() and choice() as functions, where CPython binds the methods of its
# _sysrand. Ints are 64-bit: randbits(k) of a k over 63 raises OverflowError, whatever the bits
def _urandom(n: int) -> bytes:
    return __pys_urandom(n)

def randbits(k: int) -> int:
    """getrandbits(k) -> x.  Generates an int with k random bits."""
    if k < 0:
        raise ValueError('number of bits must be non-negative')
    if k > 63:
        # Pystachy port: (where CPython returns a bigger int)
        raise OverflowError("randbits() of more than 63 bits is not supported: Pystachy's ints are "
                            "64-bit; use token_bytes() for more random bits")
    numbytes = (k + 7) // 8                       # bits / 8 and rounded up
    # Pystachy port: int.from_bytes(b) >> e, CPython's, spelled out (big endian) and computed
    # without its bits past 64: as e, the excess bits, is under 8, it is the int of b[:-1] shifted
    # left by 8 - e, with b[-1] >> e
    if numbytes == 0:
        return 0
    b = _urandom(numbytes)
    excess = numbytes * 8 - k
    x = 0
    for byte in b[:-1]:
        x = (x << 8) | byte
    return (x << (8 - excess)) | (b[-1] >> excess)

def _randbelow(n: int) -> int:
    "Return a random int in the range [0,n).  Defined for n > 0."

    k = n.bit_length()
    r = randbits(k)  # 0 <= r < 2**k
    while r >= n:
        r = randbits(k)
    return r

def choice(seq):
    """Choose a random element from a non-empty sequence."""

    # As an accommodation for NumPy, we don't use "if not seq"
    # because bool(numpy.array()) raises a ValueError.
    if not len(seq):
        raise IndexError('Cannot choose from an empty sequence')
    return seq[_randbelow(len(seq))]

def randbelow(exclusive_upper_bound):
    """Return a random int in the range [0, n)."""
    if exclusive_upper_bound <= 0:
        raise ValueError("Upper bound must be positive.")
    return _randbelow(exclusive_upper_bound)  # Pystachy port: (_sysrand._randbelow)

DEFAULT_ENTROPY = 32  # number of bytes to return by default

def token_bytes(nbytes=None):
    """Return a random byte string containing *nbytes* bytes.

    If *nbytes* is ``None`` or not supplied, a reasonable
    default is used.

    >>> token_bytes(16)  #doctest:+SKIP
    b'\\xebr\\x17D*t\\xae\\xd4\\xe3S\\xb6\\xe2\\xebP1\\x8b'

    """
    if nbytes is None:
        nbytes = DEFAULT_ENTROPY
    return _urandom(nbytes)  # Pystachy port: (_sysrand.randbytes(), os.urandom())

def token_hex(nbytes=None):
    """Return a random text string, in hexadecimal.

    The string has *nbytes* random bytes, each byte converted to two
    hex digits.  If *nbytes* is ``None`` or not supplied, a reasonable
    default is used.

    >>> token_hex(16)  #doctest:+SKIP
    'f9bf78b9a18ce6d46a0cd2b0b86df9da'

    """
    return token_bytes(nbytes).hex()

def token_urlsafe(nbytes=None):
    """Return a random URL-safe text string, in Base64 encoding.

    The string has *nbytes* random bytes.  If *nbytes* is ``None``
    or not supplied, a reasonable default is used.

    >>> token_urlsafe(16)  #doctest:+SKIP
    'Drmhze6EPcv0fN_81Bj-nA'

    """
    tok = token_bytes(nbytes)
    return base64.urlsafe_b64encode(tok).rstrip(b'=').decode('ascii')
