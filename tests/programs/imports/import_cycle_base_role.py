# A class below the import that derives from the class that waited, with another base
# declared after the import: admitted where it stands, after both
import cyb_role_a

c = cyb_role_a.Child()
print(c.visit(), c.ping())
