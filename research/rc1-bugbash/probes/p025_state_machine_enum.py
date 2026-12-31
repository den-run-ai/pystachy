from enum import Enum

class S(Enum):
    IDLE = "idle"
    RUN = "run"
    DONE = "done"

TRANS = {(S.IDLE, "start"): S.RUN, (S.RUN, "finish"): S.DONE, (S.RUN, "abort"): S.IDLE}

def drive(events):
    s = S.IDLE
    hist = [s.value]
    for e in events:
        s = TRANS.get((s, e), s)
        hist.append(s.value)
    return hist

print(drive(["start", "abort", "start", "finish", "start"]))
