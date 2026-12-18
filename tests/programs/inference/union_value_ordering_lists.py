# Two values that may both be lists of the union's values compare their items in turn, as
# CPython's lists do
import json

print(json.loads("[1]") < json.loads("[2]"))
