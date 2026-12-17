import json

docs = ['{"a": 1, "b": [1, 2.5, -3e10, 1E-5, 0], "c": "x\\u00e9y", "d": null, "e": true}',
        '  [ 1 , 2 ,3 ]  ', '12345678901234567890123', '-0.0', '[[], {}, [[[]]], {"k": {"j": []}}]',
        '"\\ud83d\\ude00 tab\\t nl\\n"', '{"n": 9223372036854775807, "m": -9223372036854775808}',
        '[1.7976931348623157e308, 5e-324, 123.456e-2]', '{"dup": 1, "dup": 2}']
for d in docs:
    v = json.loads(d)
    print(repr(v), type(v).__name__)
for bad in ['[1, 2', '{"a" 1}', 'nul', '"abc', '[1,]', '01']:
    try:
        json.loads(bad)
        print("accepted", bad)
    except json.JSONDecodeError as e:
        print("error", e.msg, e.pos)
