"""Finite union-tag facts, equalities and boolean implications for the IR proof.

Domains are sorted, distinct lists of type names. They are immutable once shared: states
copy their maps, never a domain's items. This keeps the domain independent of machine-int
width, including when the program has more union members than one word can represent.
"""
from __future__ import annotations

# (each key's value, and each name's tag as a join's representative, made once: the same keys
# recur in every state of a proof and the same names in every function)
KEY_VALUES: dict[str, str] = {}
CONSTANT_REPS: dict[str, str] = {}
VALUE_REPS: dict[str, str] = {}
# (the proofs' keys of values, "U:" + name and the like, by prefix and then name: made once, as
# the verifier makes the same keys in every state, function and pass, #1644)
PREFIXED: dict[str, dict[str, str]] = {}


def pkey(prefix: str, name: str) -> str:
    # prefix + name, a proof's key of a value (U: a box's tag, MU: what an address holds, B: a
    # word's bits, T: a tag value, D: a dynamic value's type, phi: a phi's incoming fact)
    if prefix not in PREFIXED:
        PREFIXED[prefix] = {}
    if name not in PREFIXED[prefix]:
        PREFIXED[prefix][name] = prefix + name
    return PREFIXED[prefix][name]


def key_value(k: str) -> str:
    # the value that key k's facts are about: what follows its kind's ":"
    if k not in KEY_VALUES:
        KEY_VALUES[k] = k[k.find(":") + 1:]
    return KEY_VALUES[k]


def join_rep(domain: list[str], name: str) -> str:
    # a join's representative of a key whose domain is domain and whose own representative is
    # name: equal constants prove equality even when each edge used different variable names,
    # and the prefixes keep constant representatives distinct from arbitrary variable names
    if len(domain) == 1:
        if domain[0] not in CONSTANT_REPS:
            CONSTANT_REPS[domain[0]] = "c:" + domain[0]
        return CONSTANT_REPS[domain[0]]
    if name not in VALUE_REPS:
        VALUE_REPS[name] = "v:" + name
    return VALUE_REPS[name]


def within(a: list[str], b: list[str]) -> bool:
    # is every tag of domain a one of domain b's (both sorted): a is their intersection, which
    # need not be made again (domains are immutable once shared, #1644)
    if len(a) > len(b):
        return False
    j = 0
    for t in a:
        while j < len(b) and b[j] < t:
            j += 1
        if j == len(b) or b[j] != t:
            return False
        j += 1
    return True


def union_tags(a: list[str], b: list[str]) -> list[str]:
    # (a domain that holds the other's tags is their union, which need not be made again, and a
    # new one is made in one list, #1644)
    if a == b or within(b, a):
        return a
    if within(a, b):
        return b
    out: list[str] = []
    i = 0
    j = 0
    while i < len(a) and j < len(b):
        if a[i] < b[j]:
            out.append(a[i])
            i += 1
        elif b[j] < a[i]:
            out.append(b[j])
            j += 1
        else:
            out.append(a[i])
            i += 1
            j += 1
    while i < len(a):
        out.append(a[i])
        i += 1
    while j < len(b):
        out.append(b[j])
        j += 1
    return out


def intersect_tags(a: list[str], b: list[str]) -> list[str]:
    if a == b or within(a, b):
        return a
    if within(b, a):
        return b
    out: list[str] = []
    i = 0
    j = 0
    while i < len(a) and j < len(b):
        if a[i] < b[j]:
            i += 1
        elif b[j] < a[i]:
            j += 1
        else:
            out.append(a[i])
            i += 1
            j += 1
    return out


# UnionState's tables, each by its bit in UnionState.mine, and the empty tables that a new state
# shares until it writes one (none ever writes them: every write copies a table it does not own)
NO_DOMAINS: dict[str, list[str]] = {}
NO_NAMES: dict[str, str] = {}
NO_IMPLICATIONS: dict[str, dict[str, list[str]]] = {}
NO_TRUTHS: dict[str, int] = {}
# (and the facts of a boolean that has none, which are only read)
NO_FACTS: dict[str, list[str]] = {}
# (what a state's one boolean held inline implies where no table entry is: as a key a table
# lacks, it is told apart by identity from an empty map of facts, which a boolean may imply)
ABSENT: dict[str, list[str]] = {}
# (a domain that union_join gives each key until it gives it its own)
NO_TAGS: list[str] = []
# (and the tables that a state shares until it writes them, of the keys that a write of memory may
# forget, UnionState.mem, and of the other keys that each key stands for, UnionState.others)
NO_KEYS: dict[str, bool] = {}
NO_GROUPS: dict[str, list[str]] = {}
# (the index of a list that find_at still searches, which add_once replaces with one of its own
# once the list outgrows SCAN)
NO_INDEX: dict[str, int] = {}
# (a join has a few first keys and booleans, which a list holds without a table's allocations,
# #1644; a longer list is indexed, so that many keys or booleans cost no more than a table did)
SCAN = 8
OWN_D = 1
OWN_EQ = 2
OWN_LOADED = 4
OWN_BT = 8
OWN_BF = 16
OWN_TRUTH = 32
OWN_MEM = 64
OWN_OTHERS = 128
OWN_ALL = 255


class LiveAt:
    # the values that some path may still read from one block's first op that is no phi
    # (live_values): bits of words, 32 to a word from words[base], over the function's values as
    # index numbers them. A function's blocks share index and words: a table and a set of its own
    # for each block cost most of the verifier's liveness allocations (#1644)
    def __init__(self, index: dict[str, int], words: list[int], base: int) -> None:
        self.index = index
        self.words = words
        self.base = base

    def has(self, v: str) -> bool:
        if v not in self.index:
            return False
        n = self.index[v]
        return (self.words[self.base + (n >> 5)] >> (n & 31)) & 1 != 0


class UnionState:
    def __init__(self, base: dict[str, list[str]], full: list[str], source: UnionState | None = None, private: dict[str, bool] | None = None) -> None:
        self.base = base
        self.full = full
        # (the addresses that only loads and stores of the function itself use, where the proof's
        # keys of what memory holds, "M..." of an address, are forgotten by a write that may
        # change it, UnionProof.killmem: the state then knows those keys, mem. None: it knows
        # none, and whoever forgets them looks at every key)
        self.private: dict[str, bool] | None = private if source is None else source.private
        # A copy shares its source's tables until either writes one, which it copies first: mine
        # has the bits (OWN_*) of the tables a state may write in place, and every write goes
        # through wd, weq, wloaded, wbt, wbf or wtruth. The proofs copy states at each block and
        # edge, after each pass that changes a function (PYSTACHY_IRCHECK), and most copies
        # write a table or two, if any: copying all six cost most of their allocations (#1644)
        # (a new state starts with the shared empty tables, NO_*, which it copies as it would a
        # source's)
        self.d: dict[str, list[str]] = NO_DOMAINS if source is None else source.d
        self.eq: dict[str, str] = NO_NAMES if source is None else source.eq
        # Object loads that still name the value in a private slot or global.
        # Equal tag domains do not establish identity between two objects.
        self.loaded: dict[str, str] = NO_NAMES if source is None else source.loaded
        # Domains and implication maps are immutable once shared.
        self.bt: dict[str, dict[str, list[str]]] = NO_IMPLICATIONS if source is None else source.bt
        self.bf: dict[str, dict[str, list[str]]] = NO_IMPLICATIONS if source is None else source.bf
        self.truth: dict[str, int] = NO_TRUTHS if source is None else source.truth
        # (A state's one boolean, where the truth and implication tables hold none, is held here
        # rather than in them: most states know of one boolean or none, and a table of one entry
        # costs a native dict's five allocations, three for a boolean, #1644. b1 names it, ""
        # for none; m1 is its truth, -1 where truth holds none; y1 and n1 what bt and bf hold of
        # it, ABSENT where they hold nothing. A second boolean moves it to the tables (spill), and
        # retain and drop_bool move a last one back (inline), so that a state's booleans have one
        # representation, which same compares)
        self.b1: str = "" if source is None else source.b1
        self.m1: int = -1 if source is None else source.m1
        self.y1: dict[str, list[str]] = ABSENT if source is None else source.y1
        self.n1: dict[str, list[str]] = ABSENT if source is None else source.n1
        self.live: bool = True if source is None else source.live
        # (Each key that stands for others, with those keys, eq's of it apart from itself: a key
        # forgotten finds its group here, and none where it stood for itself alone, as most do.
        # A block of many statements has a key for each value it has made, and looking for the
        # group among them all whenever one is set again made the proof's time grow with the
        # square of the block's length. A list of them is immutable once the table holds it)
        self.others: dict[str, list[str]] = NO_GROUPS if source is None else source.others
        # (The keys of d that a write of memory may forget (forgettable), and perhaps some that d
        # has no more: such a write looks at these alone, where every call that may write looked
        # at each key of the block's values so far. Only where private is given)
        self.mem: dict[str, bool] = NO_KEYS if source is None else source.mem
        self.mine = 0
        if source is not None:
            source.mine = 0

    def clone(self) -> UnionState:
        return UnionState(self.base, self.full, self)

    def wd(self) -> dict[str, list[str]]:
        # d, to write: this state's own (mine)
        if self.mine & OWN_D == 0:
            self.d = dict(self.d)
            self.mine |= OWN_D
        return self.d

    def weq(self) -> dict[str, str]:
        if self.mine & OWN_EQ == 0:
            self.eq = dict(self.eq)
            self.mine |= OWN_EQ
        return self.eq

    def wloaded(self) -> dict[str, str]:
        if self.mine & OWN_LOADED == 0:
            self.loaded = dict(self.loaded)
            self.mine |= OWN_LOADED
        return self.loaded

    def wbt(self) -> dict[str, dict[str, list[str]]]:
        if self.mine & OWN_BT == 0:
            self.bt = dict(self.bt)
            self.mine |= OWN_BT
        return self.bt

    def wbf(self) -> dict[str, dict[str, list[str]]]:
        if self.mine & OWN_BF == 0:
            self.bf = dict(self.bf)
            self.mine |= OWN_BF
        return self.bf

    def wtruth(self) -> dict[str, int]:
        if self.mine & OWN_TRUTH == 0:
            self.truth = dict(self.truth)
            self.mine |= OWN_TRUTH
        return self.truth

    def wmem(self) -> dict[str, bool]:
        if self.mine & OWN_MEM == 0:
            self.mem = dict(self.mem)
            self.mine |= OWN_MEM
        return self.mem

    def wothers(self) -> dict[str, list[str]]:
        if self.mine & OWN_OTHERS == 0:
            self.others = dict(self.others)
            self.mine |= OWN_OTHERS
        return self.others

    def index(self, private: dict[str, bool]) -> None:
        # know from here the keys that a write of memory may forget, mem: those d has now, and
        # each it gains (put, union_join). private has the addresses that no such write changes
        self.private = private
        self.mem = forgettable_keys(private, self.d)
        self.mine |= OWN_MEM

    def put(self, k: str, domain: list[str]) -> None:
        # d's entry of key k, which it may gain here: then mem's too, where a write of memory
        # may forget k
        private = self.private
        if private is not None and k not in self.d and k.startswith("M") and k not in self.mem and forgettable(private, k):
            self.wmem()[k] = True
        self.wd()[k] = domain

    def adopt(self, other: UnionState) -> None:
        # take other's domains, equalities, implications and truths (not its loads), and its
        # claim to them: other copies them before it writes them again
        self.d = other.d
        self.mem = other.mem
        self.eq = other.eq
        self.others = other.others
        self.bt = other.bt
        self.bf = other.bf
        self.truth = other.truth
        self.b1 = other.b1
        self.m1 = other.m1
        self.y1 = other.y1
        self.n1 = other.n1
        kept = OWN_D | OWN_EQ | OWN_BT | OWN_BF | OWN_TRUTH | OWN_MEM | OWN_OTHERS
        self.mine = (self.mine & OWN_LOADED) | (other.mine & kept)
        other.mine = other.mine & OWN_LOADED

    def tmask(self, b: str, default: int) -> int:
        # boolean b's truth (truth's entry), or default where there is none
        if b == self.b1 and b != "":
            return self.m1 if self.m1 >= 0 else default
        return self.truth.get(b, default)

    def yes_of(self, b: str) -> dict[str, list[str]]:
        # what boolean b implies where it holds (bt's entry), or ABSENT
        if b == self.b1 and b != "":
            return self.y1
        return self.bt[b] if b in self.bt else ABSENT

    def no_of(self, b: str) -> dict[str, list[str]]:
        # and where it fails (bf's entry), or ABSENT
        if b == self.b1 and b != "":
            return self.n1
        return self.bf[b] if b in self.bf else ABSENT

    def held(self, b: str) -> bool:
        # may boolean b's facts be written inline: it is the one held there, or the state knows of
        # none; else the one held inline moves to the tables (spill)
        if b != "" and b == self.b1:
            return True
        if b != "" and self.b1 == "" and len(self.truth) == 0 and len(self.bt) == 0 and len(self.bf) == 0:
            self.b1 = b
            return True
        self.spill()
        return False

    def spill(self) -> None:
        # the boolean held inline, to the tables, where a second one is written
        if self.b1 == "":
            return
        b = self.b1
        if self.m1 >= 0:
            self.wtruth()[b] = self.m1
        if self.y1 is not ABSENT:
            self.wbt()[b] = self.y1
        if self.n1 is not ABSENT:
            self.wbf()[b] = self.n1
        self.b1 = ""
        self.m1 = -1
        self.y1 = ABSENT
        self.n1 = ABSENT

    def inline(self) -> None:
        # where the tables hold one boolean alone and none is inline, it moves inline (once one is
        # dropped): a state's booleans have one representation
        if self.b1 != "":
            return
        b = ""
        for k in self.truth:
            if b == "":
                b = k
            elif k != b:
                return
        # (each table on its own, without a list of the two: retain asks this of every edge, #1644)
        b = lone_boolean(self.bt, b)
        if b != "\n":
            b = lone_boolean(self.bf, b)
        if b == "" or b == "\n":
            return
        self.b1 = b
        self.m1 = self.truth[b] if b in self.truth else -1
        self.y1 = self.bt[b] if b in self.bt else ABSENT
        self.n1 = self.bf[b] if b in self.bf else ABSENT
        self.truth = NO_TRUTHS
        self.bt = NO_IMPLICATIONS
        self.bf = NO_IMPLICATIONS
        self.mine = self.mine & (OWN_ALL - OWN_TRUTH - OWN_BT - OWN_BF)

    def put_truth(self, b: str, mask: int) -> None:
        if self.held(b):
            self.m1 = mask
        else:
            self.wtruth()[b] = mask

    def put_bool(self, b: str, mask: int, yes: dict[str, list[str]], no: dict[str, list[str]]) -> None:
        # boolean b's truth and what it implies where it holds (yes) and fails (no), as truth,
        # bt and bf hold them (-1 and ABSENT: nothing)
        if mask < 0 and yes is ABSENT and no is ABSENT:
            self.drop_bool(b)
            return
        if self.held(b):
            self.m1 = mask
            self.y1 = yes
            self.n1 = no
            return
        if mask >= 0:
            self.wtruth()[b] = mask
        if yes is not ABSENT:
            self.wbt()[b] = yes
        if no is not ABSENT:
            self.wbf()[b] = no

    def drop_bool(self, b: str) -> None:
        # forget all that the state knows of boolean b
        if b == self.b1 and b != "":
            self.b1 = ""
            self.m1 = -1
            self.y1 = ABSENT
            self.n1 = ABSENT
            return
        if b in self.truth:
            del self.wtruth()[b]
        if b in self.bt:
            del self.wbt()[b]
        if b in self.bf:
            del self.wbf()[b]
        self.inline()

    def dom(self, k: str) -> list[str]:
        return self.d.get(k, self.base.get(k, self.full))

    def forget(self, k: str) -> None:
        if k in self.eq:
            rep = self.eq[k]
            del self.weq()[k]
            # (rebase what is left of k's group on its least member. Most keys forgotten are in
            # no group: one that stands for itself and for no other key leaves none, and a key
            # that eq lacks stands for none, as each key that stands for another is eq's and
            # stands for itself. The group is others' of its representative and that key itself,
            # which no search among all the keys finds)
            if rep != k or rep in self.others:
                group = [x for x in self.others[rep] if x != k]
                if rep != k:
                    group.append(rep)
                group = sorted(group)
                for x in group:
                    self.weq()[x] = group[0]
                del self.wothers()[rep]
                if len(group) > 1:
                    self.wothers()[group[0]] = group[1:]
        if k in self.d:
            del self.wd()[k]
        for b in self.bt:
            if k in self.bt[b]:
                self.wbt()[b] = {x: self.bt[b][x] for x in self.bt[b] if x != k}
        for b in self.bf:
            if k in self.bf[b]:
                self.wbf()[b] = {x: self.bf[b][x] for x in self.bf[b] if x != k}
        if self.y1 is not ABSENT and k in self.y1:
            self.y1 = {x: self.y1[x] for x in self.y1 if x != k}
        if self.n1 is not ABSENT and k in self.n1:
            self.n1 = {x: self.n1[x] for x in self.n1 if x != k}

    def set(self, k: str, domain: list[str]) -> None:
        self.forget(k)
        self.put(k, domain)
        self.weq()[k] = k

    def copy(self, k: str, v: str) -> None:
        if k == v:
            return
        domain = self.dom(v)
        implied = (self.y1 is not ABSENT and v in self.y1) or (self.n1 is not ABSENT and v in self.n1)
        for b in self.bt:
            implied = implied or v in self.bt[b]
        for b in self.bf:
            implied = implied or v in self.bf[b]
        yes: dict[str, list[str]] = NO_FACTS
        no: dict[str, list[str]] = NO_FACTS
        if implied:
            yes = self.implications_of(self.bt, self.y1, v)
            no = self.implications_of(self.bf, self.n1, v)
        self.forget(k)
        self.put(k, domain)
        if v not in self.eq:
            self.weq()[v] = v
            self.put(v, domain)
        # (k, which eq lacked and so stood for no key, is one more that v's representative stands
        # for: others)
        rep = self.eq[v]
        self.weq()[k] = rep
        self.wothers()[rep] = self.others[rep] + [k] if rep in self.others else [k]
        for b in yes:
            facts = dict(self.yes_of(b))
            facts[k] = yes[b]
            if b == self.b1:
                self.y1 = facts
            else:
                self.wbt()[b] = facts
        for b in no:
            facts = dict(self.no_of(b))
            facts[k] = no[b]
            if b == self.b1:
                self.n1 = facts
            else:
                self.wbf()[b] = facts

    def implications_of(self, table: dict[str, dict[str, list[str]]], held: dict[str, list[str]], v: str) -> dict[str, list[str]]:
        # what each boolean of a table of implications, and the one held inline (its map held),
        # implies of key v, by the boolean (copy)
        found: dict[str, list[str]] = {}
        if held is not ABSENT and v in held:
            found[self.b1] = held[v]
        for b in table:
            if v in table[b]:
                found[b] = table[b][v]
        return found

    def narrow(self, k: str, domain: list[str]) -> None:
        rep = self.eq.get(k, k)
        want = intersect_tags(self.dom(k), domain)
        if len(want) == 0:
            self.live = False
        for x in self.eq:
            if self.eq[x] == rep:
                self.put(x, intersect_tags(self.dom(x), want))
        self.put(k, want)

    def cond(self, b: str, yes: bool, kept: bool = True) -> None:
        # b holds (yes) or fails from here: kept, unless the edge that this state is drops b
        # (dataflow.truth_read), where only its facts and whether the edge is live remain
        mask = self.tmask(b, 2 if b == "true" else 1 if b == "false" else 3)
        if mask & (2 if yes else 1) == 0:
            self.live = False
            return
        if kept and self.tmask(b, -1) != (2 if yes else 1):
            self.put_truth(b, 2 if yes else 1)
        self.assume(self.facts(b, yes))

    def facts(self, b: str, yes: bool) -> dict[str, list[str]]:
        # what boolean b implies of keys' domains where it holds (yes) or fails: only read
        facts = self.yes_of(b) if yes else self.no_of(b)
        return NO_FACTS if facts is ABSENT else facts

    def assume(self, facts: dict[str, list[str]]) -> None:
        # narrow the domains of facts' keys, and of the keys equal to them, to theirs (cond)
        if len(facts) == 0:
            return
        groups: dict[str, list[str]] = {}
        for k in facts:
            rep = self.eq.get(k, k)
            want = intersect_tags(self.dom(k), facts[k])
            groups[rep] = intersect_tags(groups[rep], want) if rep in groups else want
        for k in self.eq:
            rep = self.eq[k]
            if rep in groups:
                self.put(k, intersect_tags(self.dom(k), groups[rep]))
                if len(self.d[k]) == 0:
                    self.live = False
        for k in facts:
            if k not in self.eq:
                self.put(k, groups[k])
                if len(self.d[k]) == 0:
                    self.live = False

    def conditional(self, b: str, yes: bool, kept: bool = True) -> UnionState:
        other = self.clone()
        other.cond(b, yes, kept)
        return other

    def conditional_domains(self, b: str, yes: bool) -> UnionState:
        # conditional(b, yes) for its domains and whether it is live, all that a join's
        # implications read (union_join_domains, boolean): without its truth of b, and this
        # state itself where b's facts narrow nothing (#1644)
        mask = self.tmask(b, 2 if b == "true" else 1 if b == "false" else 3)
        facts = self.facts(b, yes)
        if mask & (2 if yes else 1) != 0 and len(facts) == 0:
            return self
        other = self.clone()
        if mask & (2 if yes else 1) == 0:
            other.live = False
        else:
            other.assume(facts)
        return other

    def boolean(self, b: str, yes: UnionState, no: UnionState) -> None:
        self.put_bool(b, (2 if yes.live else 0) | (1 if no.live else 0), self.changed(yes) if yes.live else NO_FACTS, self.changed(no) if no.live else NO_FACTS)

    def changed(self, other: UnionState) -> dict[str, list[str]]:
        # the domains of other's keys that differ from this state's, as a boolean implies them
        # (boolean): NO_FACTS where none does, as an implication map is never written once kept
        for k in other.d:
            if other.dom(k) != self.dom(k):
                return {k: other.dom(k) for k in other.d if other.dom(k) != self.dom(k)}
        return NO_FACTS

    def test(self, b: str, k: str, yes: list[str], no: list[str]) -> None:
        # boolean b holds where key k's object has a class of domain yes and fails where it has
        # one of no: boolean() of the states that narrow(k, yes) and narrow(k, no) would leave,
        # without copying this one for them
        holds = intersect_tags(self.dom(k), yes)
        fails = intersect_tags(self.dom(k), no)
        live_yes = self.live and len(holds) > 0
        live_no = self.live and len(fails) > 0
        self.put_bool(b, (2 if live_yes else 0) | (1 if live_no else 0), self.narrowed(k, holds) if live_yes else {}, self.narrowed(k, fails) if live_no else {})

    def narrowed(self, k: str, want: list[str]) -> dict[str, list[str]]:
        # the domains that narrowing k to want, a part of its domain, changes: of k and of each
        # key equal to it (narrow)
        rep = self.eq.get(k, k)
        facts: dict[str, list[str]] = {}
        for x in self.eq:
            if self.eq[x] == rep and x != k:
                domain = intersect_tags(self.dom(x), want)
                if domain != self.dom(x):
                    facts[x] = domain
        if want != self.dom(k):
            facts[k] = want
        return facts

    def boolcopy(self, b: str, v: str) -> None:
        yes = self.conditional(v, True)
        no = self.conditional(v, False)
        # Keep incoming-edge facts too, so a join preserves a boolean phi's implication.
        self.put_bool(b, (2 if yes.live else 0) | (1 if no.live else 0), dict(yes.d) if yes.live else {}, dict(no.d) if no.live else {})

    def same(self, other: UnionState) -> bool:
        # States in one proof share the immutable base and full domain.
        return self.d == other.d and self.eq == other.eq and self.loaded == other.loaded and self.bt == other.bt and self.bf == other.bf and self.truth == other.truth and self.live == other.live and self.b1 == other.b1 and self.m1 == other.m1 and same_facts(self.y1, other.y1) and same_facts(self.n1, other.n1)

    def needed(self, k: str, values: LiveAt) -> bool:
        # does an edge to a block that reads values from its start keep key k: a register's or a
        # slot's where the block may still read it, and any other's but the tag of a string or
        # bytes constant ("U:@s."). What such a symbol is does not depend on the path, and
        # UnionProof.box says it again at each use, so no block needs it from another. Kept, it
        # stayed in each state after the block that named it: a chain of N branches that each
        # store their own string had N such keys at its end and a different join for each branch
        # that reached one, so each block after a join was visited once for each
        v = key_value(k)
        if v.startswith("%"):
            return values.has(v)
        return not v.startswith("@s.") or not k.startswith("U:")

    def retain(self, values: LiveAt) -> None:
        # (a map is made again only where it holds something no longer needed: most edges drop
        # little of it)
        drop = False
        for v in self.loaded:
            if not values.has(v):
                drop = True
                break
        # (what is dropped goes from a table this state owns, in place, and from one it shares
        # into a table of its own made without it, #1644)
        if drop and self.mine & OWN_LOADED != 0:
            for v in [v for v in self.loaded if not values.has(v)]:
                del self.loaded[v]
        elif drop:
            self.loaded = {v: self.loaded[v] for v in self.loaded if values.has(v)}
            self.mine |= OWN_LOADED
        drop = False
        for k in self.d:
            if not self.needed(k, values):
                drop = True
                break
        if drop and self.mine & OWN_D != 0:
            for k in [k for k in self.d if not self.needed(k, values)]:
                del self.d[k]
        elif drop:
            self.d = {k: self.d[k] for k in self.d if self.needed(k, values)}
            self.mine |= OWN_D
        if drop and len(self.mem) > 0:
            # (mem's keys that d has no more go too, so that it holds what a write may forget
            # from here, not each key that some block before held)
            stale = False
            for k in self.mem:
                if k not in self.d:
                    stale = True
                    break
            if stale:
                self.mem = {k: True for k in self.mem if k in self.d}
                self.mine |= OWN_MEM
        # Representatives can name dead values. Rebase each surviving equivalence
        # class instead of dropping its relation when that representative dies;
        # a class whose members all live and whose representative is its least
        # member is as the rebasing would leave it.
        rebase = False
        for k in self.eq:
            rep = self.eq[k]
            if not self.needed(k, values) or k < rep or rep not in self.eq or self.eq[rep] != rep:
                rebase = True
                break
        if rebase:
            self.rebase(values)
        drop = False
        for k in self.truth:
            if not values.has(k):
                drop = True
                break
        if drop and self.mine & OWN_TRUTH != 0:
            for k in [k for k in self.truth if not values.has(k)]:
                del self.truth[k]
        elif drop:
            self.truth = {k: self.truth[k] for k in self.truth if values.has(k)}
            self.mine |= OWN_TRUTH
        if self.stale(self.bt, values):
            if self.mine & OWN_BT != 0:
                self.drop_implications(self.bt, values)
            else:
                self.bt = self.kept_implications(self.bt, values)
                self.mine |= OWN_BT
        if self.stale(self.bf, values):
            if self.mine & OWN_BF != 0:
                self.drop_implications(self.bf, values)
            else:
                self.bf = self.kept_implications(self.bf, values)
                self.mine |= OWN_BF
        if self.b1 != "" and not values.has(self.b1):
            self.b1 = ""
            self.m1 = -1
            self.y1 = ABSENT
            self.n1 = ABSENT
        if self.y1 is not ABSENT and self.stale_facts(self.y1, values):
            self.y1 = {k: self.y1[k] for k in self.y1 if self.needed(k, values)}
        if self.n1 is not ABSENT and self.stale_facts(self.n1, values):
            self.n1 = {k: self.n1[k] for k in self.n1 if self.needed(k, values)}
        self.inline()

    def rebase(self, values: LiveAt) -> None:
        # retain's equalities: each key still needed, with the least such key of its group (the
        # keys that had its representative) as its own, as rebuilding them in sorted order would
        # give. Most keys are a group of their own, which stays as it is: only the groups that
        # another key names are looked at, in a table this state owns (#1644)
        dead = False
        for k in self.eq:
            if not self.needed(k, values):
                dead = True
                break
        kept = 0
        for k in self.eq:
            if self.needed(k, values):
                kept += 1
        if kept == 0:
            # (none is left: the shared empty table, which a write copies first, #1644)
            self.eq = NO_NAMES
            self.others = NO_GROUPS
            self.mine = self.mine & (OWN_ALL - OWN_EQ - OWN_OTHERS)
            return
        if self.mine & OWN_EQ == 0:
            self.eq = {k: self.eq[k] for k in self.eq if self.needed(k, values)} if dead else dict(self.eq)
            self.mine |= OWN_EQ
        elif dead:
            for k in [k for k in self.eq if not self.needed(k, values)]:
                del self.eq[k]
        # (each group another key names, by its old representative: its least member, which is
        # the representative itself where that is still its own; none where each key is its
        # own, so that no table is made for them, #1644)
        grouped = False
        for k in self.eq:
            if self.eq[k] != k:
                grouped = True
                break
        if not grouped:
            # (each key stands for itself alone)
            self.others = NO_GROUPS
            self.mine = self.mine & (OWN_ALL - OWN_OTHERS)
            return
        least: dict[str, str] = {}
        for k in self.eq:
            rep = self.eq[k]
            if rep != k and (rep not in least or k < least[rep]):
                least[rep] = k
        for rep in least:
            if rep in self.eq and self.eq[rep] == rep and rep < least[rep]:
                least[rep] = rep
        for k in self.eq:
            if self.eq[k] in least:
                self.eq[k] = least[self.eq[k]]
        groups = NO_GROUPS
        for k in self.eq:
            if self.eq[k] != k:
                groups = stands_for(groups, self.eq[k], k)
        self.others = groups
        self.mine = (self.mine | OWN_OTHERS) if groups is not NO_GROUPS else self.mine & (OWN_ALL - OWN_OTHERS)

    def drop_implications(self, table: dict[str, dict[str, list[str]]], values: LiveAt) -> None:
        # retain's of a table of implications this state owns: the booleans no longer needed go,
        # and an implication map that names a key no longer needed is made again without it (a
        # map is immutable once shared)
        for b in [b for b in table]:
            if not values.has(b):
                del table[b]
            elif self.stale_facts(table[b], values):
                table[b] = {k: table[b][k] for k in table[b] if self.needed(k, values)}

    def kept_implications(self, table: dict[str, dict[str, list[str]]], values: LiveAt) -> dict[str, dict[str, list[str]]]:
        # a table of implications made of one this state shares, as drop_implications leaves it
        kept: dict[str, dict[str, list[str]]] = {}
        for b in table:
            if values.has(b):
                facts = table[b]
                kept[b] = {k: facts[k] for k in facts if self.needed(k, values)} if self.stale_facts(facts, values) else facts
        return kept

    def stale_facts(self, facts: dict[str, list[str]], values: LiveAt) -> bool:
        # does an implication map name a key no longer needed
        for k in facts:
            if not self.needed(k, values):
                return True
        return False

    def stale(self, implications: dict[str, dict[str, list[str]]], values: LiveAt) -> bool:
        # does retain drop something of implications: a boolean or a key no longer needed
        for b in implications:
            if not values.has(b):
                return True
            for k in implications[b]:
                if not self.needed(k, values):
                    return True
        return False


def forgettable(private: dict[str, bool], k: str) -> bool:
    # may a write of memory forget key k (UnionState.mem): a key of what memory holds, a field's
    # ("MF:") or an address's that is not private, of a slot that only the function's own loads
    # and stores use
    return k.startswith("M") and (k.startswith("MF:") or key_value(k) not in private)


def forgettable_keys(private: dict[str, bool], d: dict[str, list[str]]) -> dict[str, bool]:
    # the keys of domains d that a write of memory may forget (UnionState.mem)
    found: dict[str, bool] = {}
    for k in d:
        if forgettable(private, k):
            found[k] = True
    return found


def stands_for(groups: dict[str, list[str]], rep: str, k: str) -> dict[str, list[str]]:
    # groups, a table of the other keys that each key stands for (UnionState.others) that its
    # maker is still filling, with k one more of rep's: a table of its own in place of the
    # shared empty one, NO_GROUPS, which a table without groups stays
    if groups is NO_GROUPS:
        groups = {}
    if rep not in groups:
        groups[rep] = []
    groups[rep].append(k)
    return groups


def lone_boolean(table: dict[str, dict[str, list[str]]], b: str) -> str:
    # UnionState.inline's: the one boolean that b ("" for none yet) and table's keys name, or "\n"
    # where they name two
    for k in table:
        if b == "":
            b = k
        elif k != b:
            return "\n"
    return b


def implied_within(implications: dict[str, dict[str, list[str]]], d: dict[str, list[str]]) -> bool:
    # does d hold each key that an implication of the table names (implied_keys would add none)
    for condition in implications:
        for k in implications[condition]:
            if k not in d:
                return False
    return True


def same_facts(a: dict[str, list[str]], b: dict[str, list[str]]) -> bool:
    # do two inline maps of facts say the same: both ABSENT, or equal maps
    return (a is ABSENT) == (b is ABSENT) and a == b


def held_truth_or_yes(s: UnionState) -> bool:
    # does s hold a boolean inline that truth or bt would hold (union_join's booleans)
    return s.b1 != "" and (s.m1 >= 0 or s.y1 is not ABSENT)


def find_at(found: list[str], index: dict[str, int], v: str) -> int:
    # where v is in found, or -1: a list of up to SCAN names is searched, a longer one has index
    if len(found) <= SCAN:
        for y in range(len(found)):
            if found[y] == v:
                return y
        return -1
    return index.get(v, -1)


def add_once(found: list[str], index: dict[str, int], v: str) -> dict[str, int]:
    # v to found, unless found holds it, and found's index (NO_INDEX while found is searched)
    if find_at(found, index, v) >= 0:
        return index
    found.append(v)
    if len(found) == SCAN + 1:
        index = {}
        for y in range(len(found)):
            index[found[y]] = y
    elif len(found) > SCAN + 1:
        index[v] = len(found) - 1
    return index


def add_truths(found: list[str], index: dict[str, int], table: dict[str, int], held: str) -> dict[str, int]:
    # the booleans of a truth table, then the one held inline (held, "" for none), to found, each
    # once (add_once)
    for v in table:
        index = add_once(found, index, v)
    if held != "":
        index = add_once(found, index, held)
    return index


def add_implying(found: list[str], index: dict[str, int], table: dict[str, dict[str, list[str]]], held: str) -> dict[str, int]:
    # and of a table of implications
    for v in table:
        index = add_once(found, index, v)
    if held != "":
        index = add_once(found, index, held)
    return index


def held_within(s: UnionState, d: dict[str, list[str]]) -> bool:
    # does d hold each key that the implications of s's boolean held inline name
    for facts in [s.y1, s.n1]:
        if facts is not ABSENT:
            for k in facts:
                if k not in d:
                    return False
    return True


def held_keys(s: UnionState, d: dict[str, list[str]]) -> None:
    # add to a join's domains each key that the implications of s's boolean held inline name
    for facts in [s.y1, s.n1]:
        if facts is not ABSENT:
            for k in facts:
                if k not in d:
                    d[k] = NO_TAGS


def implied_keys(implications: dict[str, dict[str, list[str]]], d: dict[str, list[str]]) -> None:
    # add to a join's domains each key that an implication of the table names and they lack
    for condition in implications:
        for k in implications[condition]:
            if k not in d:
                d[k] = NO_TAGS


def union_join(a: UnionState, b: UnionState) -> UnionState:
    if not a.live:
        return b.clone()
    if not b.live:
        return a.clone()
    # (the new state knows the keys that a write of memory may forget where both states do)
    private = a.private if b.private is not None else None
    state = UnionState(a.base, a.full, None, private)
    # (the tables a join leaves empty are the new state's shared empty ones, #1644)
    if len(a.loaded) > 0 and len(b.loaded) > 0:
        state.loaded = {v: a.loaded[v] for v in a.loaded if b.loaded.get(v, "") == a.loaded[v]}
        state.mine |= OWN_LOADED
    # (the keys: a's, b's and those their implications name, in that order. Where they are a's
    # and each domain is a's, the new state shares a's domains rather than copying them, and so
    # its equalities, where each key's representative is a's, #1644)
    shared = True
    for k in b.d:
        if k not in a.d:
            shared = False
            break
    if shared:
        shared = implied_within(a.bt, a.d) and implied_within(a.bf, a.d) and implied_within(b.bt, a.d) and implied_within(b.bf, a.d) and held_within(a, a.d) and held_within(b, a.d)
    if shared:
        for k in a.d:
            if union_tags(a.d[k], b.dom(k)) is not a.d[k]:
                shared = False
                break
    d = a.d
    if shared:
        # (shared as a clone shares them: a copies them before it writes them again; and so the
        # keys of them that a write of memory may forget)
        state.d = d
        state.mem = a.mem
        a.mine = a.mine & (OWN_ALL - OWN_D - OWN_MEM)
    else:
        d = dict(a.d)
        state.d = d
        state.mine |= OWN_D
        for k in b.d:
            if k not in d:
                d[k] = NO_TAGS
        had = len(d)
        # A parameter-backed comparison can have no unconditional override at all.
        # Its domain still has to participate in a join of the saved condition.
        held_keys(a, d)
        implied_keys(a.bt, d)
        implied_keys(a.bf, d)
        held_keys(b, d)
        implied_keys(b.bt, d)
        implied_keys(b.bf, d)
        if private is not None:
            if len(d) != had:
                # (the keys that a write of memory may forget: of them all, where an
                # implication named one that neither state's domains had)
                state.mem = forgettable_keys(private, d)
                state.mine |= OWN_MEM
            else:
                # (and a's and b's otherwise, a's own table where it has b's)
                state.mem = a.mem
                a.mine = a.mine & (OWN_ALL - OWN_MEM)
                for k in b.mem:
                    if k not in a.mem:
                        state.wmem()[k] = True
    keys = sorted(d)
    # (each key's representative is the first key whose pair of representatives (lr, rr) it
    # shares; most lr meet one rr alone, which others holds no table for, and the first key's
    # rr is found again rather than kept. The first keys are two lists rather than a table: a
    # join has a few, #1644, and lrat indexes lrs where it has more, find_at)
    lrs: list[str] = []
    lrat = NO_INDEX
    firsts: list[str] = []
    others: dict[str, dict[str, str]] = {}
    # (the equalities are a's until a key's representative is not: then a table of their own,
    # and one of the other keys that each key stands for, UnionState.others)
    eq = a.eq
    own = len(a.eq) != len(keys)
    groups = NO_GROUPS
    if own:
        eq = state.weq()
    for x in range(len(keys)):
        k = keys[x]
        left = a.dom(k)
        right = b.dom(k)
        if not shared:
            d[k] = union_tags(left, right)
        lr = join_rep(left, a.eq.get(k, k))
        rr = join_rep(right, b.eq.get(k, k))
        at = find_at(lrs, lrat, lr)
        rep = k
        if at < 0:
            lrat = add_once(lrs, lrat, lr)
            firsts.append(k)
        elif join_rep(b.dom(firsts[at]), b.eq.get(firsts[at], firsts[at])) == rr:
            rep = firsts[at]
        else:
            if lr not in others:
                others[lr] = {}
            if rr not in others[lr]:
                others[lr][rr] = k
            rep = others[lr][rr]
        if not own and (k not in a.eq or a.eq[k] != rep):
            own = True
            eq = state.weq()
            for y in range(x):
                eq[keys[y]] = a.eq[keys[y]]
                if a.eq[keys[y]] != keys[y]:
                    groups = stands_for(groups, a.eq[keys[y]], keys[y])
        if own:
            eq[k] = rep
            if rep != k:
                groups = stands_for(groups, rep, k)
    if not own:
        state.eq = a.eq
        state.others = a.others
        a.mine = a.mine & (OWN_ALL - OWN_EQ - OWN_OTHERS)
    elif groups is not NO_GROUPS:
        state.others = groups
        state.mine |= OWN_OTHERS
    if len(a.truth) + len(b.truth) + len(a.bt) + len(b.bt) == 0 and not held_truth_or_yes(a) and not held_truth_or_yes(b):
        return state
    # (the booleans that truth or bt holds, a's and then b's, in a list rather than a table: a
    # join has a few, #1644, and seen indexes the list where it has more, add_once)
    booleans: list[str] = []
    seen = add_truths(booleans, NO_INDEX, a.truth, a.b1 if a.m1 >= 0 else "")
    seen = add_truths(booleans, seen, b.truth, b.b1 if b.m1 >= 0 else "")
    seen = add_implying(booleans, seen, a.bt, a.b1 if a.y1 is not ABSENT else "")
    add_implying(booleans, seen, b.bt, b.b1 if b.y1 is not ABSENT else "")
    for v in booleans:
        yes = union_join_domains(a.conditional_domains(v, True), b.conditional_domains(v, True), keys)
        no = union_join_domains(a.conditional_domains(v, False), b.conditional_domains(v, False), keys)
        state.boolean(v, yes, no)
    return state


def union_join_domains(a: UnionState, b: UnionState, keys: list[str]) -> UnionState:
    # Only domains and reachability feed boolean(); an unreachable edge adds no facts.
    if not a.live:
        return b
    if not b.live:
        return a
    state = UnionState(a.base, a.full)
    state.d = {k: union_tags(a.dom(k), b.dom(k)) for k in keys}
    state.mine |= OWN_D
    return state
