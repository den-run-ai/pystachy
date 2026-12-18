import cyb_sec_a
import cyb_sec_r


class Mid(cyb_sec_a.Base, cyb_sec_r.Role):
    def ping(self) -> str:
        return "accepted"
