# ... and one named through its module (class Mid(cyb_c.Base), cyb_d), which that module's
# class derives from in turn (cyb_c.Sub)
import cyb_c

s = cyb_c.Sub()
print(s.visit(), isinstance(s, cyb_c.Base), isinstance(s, cyb_c.cyb_d.Mid))
