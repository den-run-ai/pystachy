"""Heap queue algorithm (a.k.a. priority queue).

Heaps are arrays for which a[k] <= a[2*k+1] and a[k] <= a[2*k+2] for
all k, counting elements from 0.  For the sake of comparison,
non-existing elements are considered to be infinite.  The interesting
property of a heap is that a[0] is always its smallest element.

Usage:

heap = []            # creates an empty heap
heappush(heap, item) # pushes a new item on the heap
item = heappop(heap) # pops the smallest item from the heap
item = heap[0]       # smallest item on the heap without popping it
heapify(x)           # transforms list into a heap, in-place, in linear time
item = heappushpop(heap, item) # pushes a new item and then returns
                               # the smallest item; the heap size is unchanged
item = heapreplace(heap, item) # pops and returns smallest item, and adds
                               # new item; the heap size is unchanged

Our API differs from textbook heap algorithms as follows:

- We use 0-based indexing.  This makes the relationship between the
  index for a node and the indexes for its children slightly less
  obvious, but is more suitable since Python uses 0-based indexing.

- Our heappop() method returns the smallest item, not the largest.

These two make it possible to view the heap as a regular Python list
without surprises: heap[0] is the smallest item, and heap.sort()
maintains the heap invariant!
"""

# Original code by Kevin O'Connor, augmented by Tim Peters and Raymond Hettinger

__about__ = """Heap queues

[explanation by François Pinard]

Heaps are arrays for which a[k] <= a[2*k+1] and a[k] <= a[2*k+2] for
all k, counting elements from 0.  For the sake of comparison,
non-existing elements are considered to be infinite.  The interesting
property of a heap is that a[0] is always its smallest element.

The strange invariant above is meant to be an efficient memory
representation for a tournament.  The numbers below are `k', not a[k]:

                                   0

                  1                                 2

          3               4                5               6

      7       8       9       10      11      12      13      14

    15 16   17 18   19 20   21 22   23 24   25 26   27 28   29 30


In the tree above, each cell `k' is topping `2*k+1' and `2*k+2'.  In
a usual binary tournament we see in sports, each cell is the winner
over the two cells it tops, and we can trace the winner down the tree
to see all opponents s/he had.  However, in many computer applications
of such tournaments, we do not need to trace the history of a winner.
To be more memory efficient, when a winner is promoted, we try to
replace it by something else at a lower level, and the rule becomes
that a cell and the two cells it tops contain three different items,
but the top cell "wins" over the two topped cells.

If this heap invariant is protected at all time, index 0 is clearly
the overall winner.  The simplest algorithmic way to remove it and
find the "next" winner is to move some loser (let's say cell 30 in the
diagram above) into the 0 position, and then percolate this new 0 down
the tree, exchanging values, until the invariant is re-established.
This is clearly logarithmic on the total number of items in the tree.
By iterating over all items, you get an O(n ln n) sort.

A nice feature of this sort is that you can efficiently insert new
items while the sort is going on, provided that the inserted items are
not "better" than the last 0'th element you extracted.  This is
especially useful in simulation contexts, where the tree holds all
incoming events, and the "win" condition means the smallest scheduled
time.  When an event schedule other events for execution, they are
scheduled into the future, so they can easily go into the heap.  So, a
heap is a good structure for implementing schedulers (this is what I
used for my MIDI sequencer :-).

Various structures for implementing schedulers have been extensively
studied, and heaps are good for this, as they are reasonably speedy,
the speed is almost constant, and the worst case is not much different
than the average case.  However, there are other representations which
are more efficient overall, yet the worst cases might be terrible.

Heaps are also very useful in big disk sorts.  You most probably all
know that a big sort implies producing "runs" (which are pre-sorted
sequences, which size is usually related to the amount of CPU memory),
followed by a merging passes for these runs, which merging is often
very cleverly organised[1].  It is very important that the initial
sort produces the longest runs possible.  Tournaments are a good way
to that.  If, using all the memory available to hold a tournament, you
replace and percolate items that happen to fit the current run, you'll
produce runs which are twice the size of the memory for random input,
and much better for input fuzzily ordered.

Moreover, if you output the 0'th item on disk and get an input which
may not fit in the current tournament (because the value "wins" over
the last output value), it cannot fit in the heap, so the size of the
heap decreases.  The freed memory could be cleverly reused immediately
for progressively building a second heap, which grows at exactly the
same rate the first heap is melting.  When the first heap completely
vanishes, you switch heaps and start a new run.  Clever and quite
effective!

In a word, heaps are useful memory structures to know.  I use them in
a few applications, and I think it is good to keep a `heap' module
around. :-)

--------------------
[1] The disk balancing algorithms which are current, nowadays, are
more annoying than clever, and this is a consequence of the seeking
capabilities of the disks.  On devices which cannot seek, like big
tape drives, the story was quite different, and one had to be very
clever to ensure (far in advance) that each tape movement will be the
most effective possible (that is, will best participate at
"progressing" the merge).  Some tapes were even able to read
backwards, and this was also used to avoid the rewinding time.
Believe me, real good tape sorts were quite spectacular to watch!
From all times, sorting has always been a Great Art! :-)
"""

__all__ = ['heappush', 'heappop', 'heapify', 'heapreplace', 'merge',
           'nlargest', 'nsmallest', 'heappushpop']

def heappush(heap, item):
    """Push item onto heap, maintaining the heap invariant."""
    heap.append(item)
    _siftdown(heap, 0, len(heap)-1)

def heappop(heap):
    """Pop the smallest item off the heap, maintaining the heap invariant."""
    # Pystachy port: there is no _heapq, whose C functions CPython imports over these (below):
    # they follow Modules/_heapqmodule.c of CPython 3.13.16, here its IndexError's message
    if len(heap) == 0:
        raise IndexError('index out of range')
    lastelt = heap.pop()    # raises appropriate IndexError if heap is empty
    if heap:
        returnitem = heap[0]
        heap[0] = lastelt
        _siftup(heap, 0)
        return returnitem
    return lastelt

def heapreplace(heap, item):
    """Pop and return the current smallest value, and add the new item.

    This is more efficient than heappop() followed by heappush(), and can be
    more appropriate when using a fixed-size heap.  Note that the value
    returned may be larger than item!  That constrains reasonable uses of
    this routine unless written as part of a conditional replacement:

        if item > heap[0]:
            item = heapreplace(heap, item)
    """
    if len(heap) == 0:
        raise IndexError('index out of range')  # Pystachy port: as heappop()
    returnitem = heap[0]    # raises appropriate IndexError if heap is empty
    heap[0] = item
    _siftup(heap, 0)
    return returnitem

def heappushpop(heap, item):
    """Fast version of a heappush followed by a heappop."""
    # Pystachy port: as heappop(), and the comparison may empty the heap
    if len(heap) == 0 or not heap[0] < item:
        return item
    if len(heap) == 0:
        raise IndexError('index out of range')
    returnitem = heap[0]
    heap[0] = item
    _siftup(heap, 0)
    return returnitem

def heapify(x):
    """Transform list into a heap, in-place, in O(len(x)) time."""
    n = len(x)
    # Transform bottom-up.  The largest index there's any point to looking at
    # is the largest with a child index in-range, so must have 2*i + 1 < n,
    # or i < (n-1)/2.  If n is even = 2*j, this is (2*j-1)/2 = j-1/2 so
    # j-1 is the largest, which is n//2 - 1.  If n is odd = 2*j+1, this is
    # (2*j+1-1)/2 = j so j-1 is the largest, and that's again n//2-1.
    if n > 2500:
        _heapify_cached(x, False)  # Pystachy port: as heappop()
        return
    for i in reversed(range(n//2)):
        _siftup(x, i)

def _keep_top_bit(n):
    # Pystachy port: as heappop(), for _heapify_cached()
    i = 0
    while n > 1:
        n >>= 1
        i += 1
    return n << i

def _heapify_cached(x, maxheap):
    # Pystachy port: as heappop(), the C module's heapify of a heap past 2500 items, which sifts
    # each parent as soon as its two children are heaps: the same comparisons and heap, in an
    # order that keeps the children in cache
    m = len(x) >> 1
    leftmost = _keep_top_bit(m + 1) - 1
    mhalf = m >> 1
    for i in range(leftmost - 1, mhalf - 1, -1):
        _siftup_parents(x, i, maxheap)
    for i in range(m - 1, leftmost - 1, -1):
        _siftup_parents(x, i, maxheap)

def _siftup_parents(x, j, maxheap):
    # Pystachy port: for _heapify_cached(), j, then its parent while j is a left child (whose
    # sibling, sifted before it, is a heap too)
    while True:
        if maxheap:
            _siftup_max(x, j)
        else:
            _siftup(x, j)
        if not j & 1:
            break
        j >>= 1

def _heappop_max(heap):
    """Maxheap version of a heappop."""
    if len(heap) == 0:
        raise IndexError('index out of range')  # Pystachy port: as heappop()
    lastelt = heap.pop()    # raises appropriate IndexError if heap is empty
    if heap:
        returnitem = heap[0]
        heap[0] = lastelt
        _siftup_max(heap, 0)
        return returnitem
    return lastelt

def _heapreplace_max(heap, item):
    """Maxheap version of a heappop followed by a heappush."""
    if len(heap) == 0:
        raise IndexError('index out of range')  # Pystachy port: as heappop()
    returnitem = heap[0]    # raises appropriate IndexError if heap is empty
    heap[0] = item
    _siftup_max(heap, 0)
    return returnitem

def _heapify_max(x):
    """Transform list into a maxheap, in-place, in O(len(x)) time."""
    n = len(x)
    if n > 2500:
        _heapify_cached(x, True)  # Pystachy port: as heappop()
        return
    for i in reversed(range(n//2)):
        _siftup_max(x, i)

# 'heap' is a heap at all indices >= startpos, except possibly for pos.  pos
# is the index of a leaf with a possibly out-of-order value.  Restore the
# heap invariant.
def _siftdown(heap, startpos, pos):
    # Pystachy port: as heappop(): newitem trades places with each parent it passes, so that
    # a comparison that changes the list finds all its items there, and one that changes its
    # size raises the C module's RuntimeError
    size = len(heap)
    if pos >= size:
        raise IndexError('index out of range')
    newitem = heap[pos]
    # Follow the path to the root, moving parents down until finding a place
    # newitem fits.
    while pos > startpos:
        parentpos = (pos - 1) >> 1
        parent = heap[parentpos]
        less = newitem < parent
        if size != len(heap):
            raise RuntimeError('list changed size during iteration')
        if not less:
            break
        parent = heap[parentpos]
        newitem = heap[pos]
        heap[parentpos] = newitem
        heap[pos] = parent
        pos = parentpos

# The child indices of heap index pos are already heaps, and we want to make
# a heap at index pos too.  We do this by bubbling the smaller child of
# pos up (and so on with that child's children, etc) until hitting a leaf,
# then using _siftdown to move the oddball originally at index pos into place.
#
# We *could* break out of the loop as soon as we find a pos where newitem <=
# both its children, but turns out that's not a good idea, and despite that
# many books write the algorithm that way.  During a heap pop, the last array
# element is sifted in, and that tends to be large, so that comparing it
# against values starting from the root usually doesn't pay (= usually doesn't
# get us out of the loop early).  See Knuth, Volume 3, where this is
# explained and quantified in an exercise.
#
# Cutting the # of comparisons is important, since these routines have no
# way to extract "the priority" from an array element, so that intelligence
# is likely to be hiding in custom comparison methods, or in array elements
# storing (priority, record) tuples.  Comparisons are thus potentially
# expensive.
#
# On random arrays of length 1000, making this change cut the number of
# comparisons made by heapify() a little, and those made by exhaustive
# heappop() a lot, in accord with theory.  Here are typical results from 3
# runs (3 just to demonstrate how small the variance is):
#
# Compares needed by heapify     Compares needed by 1000 heappops
# --------------------------     --------------------------------
# 1837 cut to 1663               14996 cut to 8680
# 1855 cut to 1659               14966 cut to 8678
# 1847 cut to 1660               15024 cut to 8703
#
# Building the heap by using heappush() 1000 times instead required
# 2198, 2148, and 2219 compares:  heapify() is more efficient, when
# you can use it.
#
# The total compares needed by list.sort() on the same lists were 8627,
# 8627, and 8632 (this should be compared to the sum of heapify() and
# heappop() compares):  list.sort() is (unsurprisingly!) more efficient
# for sorting.

def _siftup(heap, pos):
    # Pystachy port: as _siftdown(), the item at pos trades places with the smaller child
    endpos = len(heap)
    startpos = pos
    if pos >= endpos:
        raise IndexError('index out of range')
    # Bubble up the smaller child until hitting a leaf.
    limit = endpos >> 1    # smallest pos that has no child
    while pos < limit:
        # Set childpos to index of smaller child.
        childpos = 2*pos + 1    # leftmost child position
        if childpos + 1 < endpos:
            if not heap[childpos] < heap[childpos + 1]:
                childpos += 1
            if endpos != len(heap):
                raise RuntimeError('list changed size during iteration')
        # Move the smaller child up.
        child = heap[childpos]
        heap[childpos] = heap[pos]
        heap[pos] = child
        pos = childpos
    # Bubble it up to its final resting place (by sifting its parents down).
    _siftdown(heap, startpos, pos)

def _siftdown_max(heap, startpos, pos):
    'Maxheap variant of _siftdown'
    # Pystachy port: as _siftdown()
    size = len(heap)
    if pos >= size:
        raise IndexError('index out of range')
    newitem = heap[pos]
    # Follow the path to the root, moving parents down until finding a place
    # newitem fits.
    while pos > startpos:
        parentpos = (pos - 1) >> 1
        parent = heap[parentpos]
        less = parent < newitem
        if size != len(heap):
            raise RuntimeError('list changed size during iteration')
        if not less:
            break
        parent = heap[parentpos]
        newitem = heap[pos]
        heap[parentpos] = newitem
        heap[pos] = parent
        pos = parentpos

def _siftup_max(heap, pos):
    'Maxheap variant of _siftup'
    # Pystachy port: as _siftup()
    endpos = len(heap)
    startpos = pos
    if pos >= endpos:
        raise IndexError('index out of range')
    # Bubble up the larger child until hitting a leaf.
    limit = endpos >> 1    # smallest pos that has no child
    while pos < limit:
        # Set childpos to index of larger child.
        childpos = 2*pos + 1    # leftmost child position
        if childpos + 1 < endpos:
            if not heap[childpos + 1] < heap[childpos]:
                childpos += 1
            if endpos != len(heap):
                raise RuntimeError('list changed size during iteration')
        # Move the larger child up.
        child = heap[childpos]
        heap[childpos] = heap[pos]
        heap[pos] = child
        pos = childpos
    # Bubble it up to its final resting place (by sifting its parents down).
    _siftdown_max(heap, startpos, pos)

def _merge_heapify(h, reverse):
    # Pystachy port: (merge()'s _heapify)
    if reverse:
        _heapify_max(h)
    else:
        heapify(h)


def _merge_pop(h, reverse):
    # Pystachy port: (merge()'s _heappop)
    if reverse:
        _heappop_max(h)
    else:
        heappop(h)


def _merge_replace(h, item, reverse):
    # Pystachy port: (merge()'s _heapreplace)
    if reverse:
        _heapreplace_max(h, item)
    else:
        heapreplace(h, item)


def merge(*iterables, key=None, reverse=False):
    '''Merge multiple sorted inputs into a single sorted output.

    Similar to sorted(itertools.chain(*iterables)) but returns a generator,
    does not pull the data into memory all at once, and assumes that each of
    the input streams is already sorted (smallest to largest).

    >>> list(merge([1,3,5,7], [0,2,4,8], [5,10,15,20], [], [25]))
    [0, 1, 2, 3, 4, 5, 5, 7, 8, 10, 15, 20, 25]

    If *key* is not None, applies a key function to each element to determine
    its sort order.

    >>> list(merge(['dog', 'horse'], ['cat', 'fish', 'kangaroo'], key=len))
    ['dog', 'cat', 'fish', 'horse', 'kangaroo']

    '''

    # Pystachy port: the heap holds (value, order) tuples, or (key, order) ones with the values in
    # a dict by order, and the iterators are in a dict by order, where CPython's heap holds lists of
    # a value, its order and its iterator's __next__ (and of its key): a list holds items of one
    # type. Each stream gives its first value and each next one in CPython's order, with key()
    # called after each, and the orders break ties as CPython's do
    # Pystachy port: no iterables merge to nothing, which the code below would compile with no
    # type for their values (the tuple of none of them has a length known as the program compiles)
    if len(iterables) == 0:
        return
    h = []
    its = {}

    # Pystachy port: _merge_heapify(), _merge_pop() and _merge_replace() choose the min-heap or
    # the max-heap function, where CPython binds one of each to a name (each function is a type)
    direction = -1 if reverse else 1

    if key is None:
        for order, iterable in enumerate(iterables):
            it = iter(iterable)
            try:
                h.append((next(it), order * direction))
            except StopIteration:
                continue
            its[order] = it
        _merge_heapify(h, reverse)
        while len(h) > 1:
            try:
                while True:
                    value, order = h[0]
                    yield value
                    # raises StopIteration when exhausted
                    _merge_replace(h, (next(its[order * direction]), order), reverse)  # restore heap condition
            except StopIteration:
                _merge_pop(h, reverse)      # remove empty iterator
        if h:
            # fast case when only a single iterator remains
            value, order = h[0]
            yield value
            yield from its[order * direction]
        return

    values = {}
    for order, iterable in enumerate(iterables):
        it = iter(iterable)
        try:
            value = next(it)
        except StopIteration:
            continue
        h.append((key(value), order * direction))
        its[order] = it
        values[order] = value
    _merge_heapify(h, reverse)
    while len(h) > 1:
        try:
            while True:
                key_value, order = h[0]
                value = values[order * direction]
                yield value
                value = next(its[order * direction])
                values[order * direction] = value
                _merge_replace(h, (key(value), order), reverse)
        except StopIteration:
            _merge_pop(h, reverse)
    if h:
        key_value, order = h[0]
        yield values[order * direction]
        yield from its[order * direction]


# Algorithm notes for nlargest() and nsmallest()
# ==============================================
#
# Make a single pass over the data while keeping the k most extreme values
# in a heap.  Memory consumption is limited to keeping k values in a list.
#
# Measured performance for random inputs:
#
#                                   number of comparisons
#    n inputs     k-extreme values  (average of 5 trials)   % more than min()
# -------------   ----------------  ---------------------   -----------------
#      1,000           100                  3,317               231.7%
#     10,000           100                 14,046                40.5%
#    100,000           100                105,749                 5.7%
#  1,000,000           100              1,007,751                 0.8%
# 10,000,000           100             10,009,401                 0.1%
#
# Theoretical number of comparisons for k smallest of n random inputs:
#
# Step   Comparisons                  Action
# ----   --------------------------   ---------------------------
#  1     1.66 * k                     heapify the first k-inputs
#  2     n - k                        compare remaining elements to top of heap
#  3     k * (1 + lg2(k)) * ln(n/k)   replace the topmost value on the heap
#  4     k * lg2(k) - (k/2)           final sort of the k most extreme values
#
# Combining and simplifying for a rough estimate gives:
#
#        comparisons = n + k * (log(k, 2) * log(n/k) + log(k, 2) + log(n/k))
#
# Computing the number of comparisons for step 3:
# -----------------------------------------------
# * For the i-th new value from the iterable, the probability of being in the
#   k most extreme values is k/i.  For example, the probability of the 101st
#   value seen being in the 100 most extreme values is 100/101.
# * If the value is a new extreme value, the cost of inserting it into the
#   heap is 1 + log(k, 2).
# * The probability times the cost gives:
#            (k/i) * (1 + log(k, 2))
# * Summing across the remaining n-k elements gives:
#            sum((k/i) * (1 + log(k, 2)) for i in range(k+1, n+1))
# * This reduces to:
#            (H(n) - H(k)) * k * (1 + log(k, 2))
# * Where H(n) is the n-th harmonic number estimated by:
#            gamma = 0.5772156649
#            H(n) = log(n, e) + gamma + 1 / (2 * n)
#   http://en.wikipedia.org/wiki/Harmonic_series_(mathematics)#Rate_of_divergence
# * Substituting the H(n) formula:
#            comparisons = k * (1 + log(k, 2)) * (log(n/k, e) + (1/n - 1/k) / 2)
#
# Worst-case for step 3:
# ----------------------
# In the worst case, the input data is reversed sorted so that every new element
# must be inserted in the heap:
#
#             comparisons = 1.66 * k + log(k, 2) * (n - k)
#
# Alternative Algorithms
# ----------------------
# Other algorithms were not used because they:
# 1) Took much more auxiliary memory,
# 2) Made multiple passes over the data.
# 3) Made more comparisons in common cases (small k, large n, semi-random input).
# See the more detailed comparison of approach at:
# http://code.activestate.com/recipes/577573-compare-algorithms-for-heapqsmallest

def nsmallest(n, iterable, key=None):
    """Find the n smallest elements in a dataset.

    Equivalent to:  sorted(iterable, key=key)[:n]
    """

    # Short-cut for n==1 is to use min()
    if n == 1:
        # Pystachy port: the subset has no iterators, no object() and no min(default=): it is the
        # iterable or a list of its items (as below), and an empty one gives []
        it = iterable if isinstance(iterable, list) else [elem for elem in iterable]
        return [min(it, key=key)] if it else []

    # When n>=size, it's faster to use sorted()
    try:
        # Pystachy port: len() of an iterable without __len__ is a compile-time error, so its
        # TypeError is raised here (hasattr() is decided by the iterable's type)
        if not hasattr(iterable, '__len__'):
            raise TypeError
        size = len(iterable)
    except (TypeError, AttributeError):
        pass
    else:
        if n >= size:
            return sorted(iterable, key=key)[:n]

    # When key is none, use simpler decoration
    if key is None:
        # Pystachy port: for iter(), as the subset has no iterators, it is the iterable where it is
        # a list, else a list of its items (a comprehension: list() would call an object's __len__,
        # which iter() does not); result takes its first n by index, as range() cannot be nested in
        # zip(), an empty one returns [] (its tuples are not of the items' type), and the loop skips
        # them
        it = iterable if isinstance(iterable, list) else [elem for elem in iterable]
        # put the range(n) first so that zip() doesn't
        # consume one too many elements from the iterator
        result = [(it[i], i) for i in range(min(n, len(it)))]  # Pystachy port: (above)
        if not result:
            return []  # Pystachy port: (above)
        _heapify_max(result)
        top = result[0][0]
        order = n
        _heapreplace = _heapreplace_max
        for i, elem in enumerate(it):  # Pystachy port: (above)
            if i < n:
                continue
            if elem < top:
                _heapreplace(result, (elem, order))
                top, _order = result[0]
                order += 1
        result.sort()
        return [elem for (elem, order) in result]

    # General case, slowest method
    # Pystachy port: it, [] and the loop that skips the first n as above; result is filled by a
    # loop that reads each of the first n items once, before its key is called, as zip()'s
    # iterator reads them (a key may change the list)
    it = iterable if isinstance(iterable, list) else [elem for elem in iterable]
    result = []
    i = 0
    while i < n and i < len(it):
        elem = it[i]
        result.append((key(elem), i, elem))
        i += 1
    if not result:
        return []
    _heapify_max(result)
    top = result[0][0]
    order = n
    _heapreplace = _heapreplace_max
    for i, elem in enumerate(it):  # Pystachy port: (above)
        if i < n:
            continue
        k = key(elem)
        if k < top:
            _heapreplace(result, (k, order, elem))
            top, _order, _elem = result[0]
            order += 1
    result.sort()
    return [elem for (k, order, elem) in result]

def nlargest(n, iterable, key=None):
    """Find the n largest elements in a dataset.

    Equivalent to:  sorted(iterable, key=key, reverse=True)[:n]
    """

    # Short-cut for n==1 is to use max()
    if n == 1:
        # Pystachy port: as in nsmallest()
        it = iterable if isinstance(iterable, list) else [elem for elem in iterable]
        return [max(it, key=key)] if it else []

    # When n>=size, it's faster to use sorted()
    try:
        if not hasattr(iterable, '__len__'):  # Pystachy port: as in nsmallest()
            raise TypeError
        size = len(iterable)
    except (TypeError, AttributeError):
        pass
    else:
        if n >= size:
            return sorted(iterable, key=key, reverse=True)[:n]

    # When key is none, use simpler decoration
    if key is None:
        # Pystachy port: as in nsmallest(), with -i for the i of range(0, -n, -1)
        it = iterable if isinstance(iterable, list) else [elem for elem in iterable]
        result = [(it[i], -i) for i in range(min(n, len(it)))]
        if not result:
            return []  # Pystachy port: (above)
        heapify(result)
        top = result[0][0]
        order = -n
        _heapreplace = heapreplace
        for i, elem in enumerate(it):  # Pystachy port: (above)
            if i < n:
                continue
            if top < elem:
                _heapreplace(result, (elem, order))
                top, _order = result[0]
                order -= 1
        result.sort(reverse=True)
        return [elem for (elem, order) in result]

    # General case, slowest method
    # Pystachy port: it, result and [] as in nsmallest(), with -i for the i of range(0, -n, -1)
    it = iterable if isinstance(iterable, list) else [elem for elem in iterable]
    result = []
    i = 0
    while i < n and i < len(it):
        elem = it[i]
        result.append((key(elem), -i, elem))
        i += 1
    if not result:
        return []
    heapify(result)
    top = result[0][0]
    order = -n
    _heapreplace = heapreplace
    for i, elem in enumerate(it):  # Pystachy port: (above)
        if i < n:
            continue
        k = key(elem)
        if top < k:
            _heapreplace(result, (k, order, elem))
            top, _order, _elem = result[0]
            order -= 1
    result.sort(reverse=True)
    return [elem for (k, order, elem) in result]

# If available, use C implementation
try:
    from _heapq import *
except ImportError:
    pass
try:
    from _heapq import _heapreplace_max
except ImportError:
    pass
try:
    from _heapq import _heapify_max
except ImportError:
    pass
try:
    from _heapq import _heappop_max
except ImportError:
    pass


if __name__ == "__main__":

    import doctest # pragma: no cover
    print(doctest.testmod()) # pragma: no cover
