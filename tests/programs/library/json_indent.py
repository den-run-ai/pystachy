# json.dumps(indent=...) of typed JSON values: each item of a list or dict on its own line, as
# CPython writes them. Covers nested and empty containers, an int and a str indent, zero and
# negative widths, separators and sort_keys beside it, non-ASCII text, and a round trip.
import json


def show(label: str, text: str) -> None:
    print(label, len(text), text.count("\n"))
    print(text)


doc = json.loads('{"name": "caf\\u00e9", "tags": ["a", "b"], "empty": [], "none": {},'
                 ' "deep": {"xs": [1, [2, [], {}], {"k": null}], "ok": true, "ratio": 0.5}}')
show("two", json.dumps(doc, indent=2))
show("four", json.dumps(doc, indent=4, sort_keys=True))
show("zero", json.dumps(doc, indent=0))
show("negative", json.dumps(doc, indent=-3))
show("tab", json.dumps(doc, indent="\t"))
show("text", json.dumps(doc, indent="--", ensure_ascii=False))
show("empty text", json.dumps(doc, indent=""))
show("separators", json.dumps(doc, indent=1, separators=(" ,", " = ")))
show("compact separators", json.dumps(doc, indent=2, separators=(",", ":")))
show("none", json.dumps(doc, indent=None))
show("none separators", json.dumps(doc, indent=None, separators=(",", ":")))

for text in ["[]", "{}", "[[]]", "[{}]", '{"a": []}', '{"a": {}}', "null", "1.5", '"x"', "[1]", '{"a": 1}',
             "[[[[]]]]", '[[1, 2], [3], []]', '{"a": {"b": {"c": {}}}}']:
    value = json.loads(text)
    out = json.dumps(value, indent=2)
    print(repr(out), json.loads(out) == value)

# a width chosen at run time, and an indent that is an int or a str
widths = [0, 1, 3]
for width in widths:
    print(repr(json.dumps(json.loads('{"k": [1, {"z": []}]}'), indent=width)))
chosen: list[int | str] = [2, ">", 0, ""]
for indent in chosen:
    print(repr(json.dumps(json.loads('[1, {"a": [true]}]'), indent=indent)))

# the same list twice in a document is not a circular reference; the text keeps both copies
rows = json.loads('[{"id": 1}, {"id": 2}]')
if isinstance(rows, list):
    rows.append(rows[0])
print(json.dumps(rows, indent=1, sort_keys=True))
print(json.dumps(json.loads('"\\u00e9\\ud83d\\ude00"'), indent=2), json.dumps(json.loads('["\\u00e9"]'), indent=2, ensure_ascii=False))
