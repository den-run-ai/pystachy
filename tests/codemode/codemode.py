# CPython's stand-in for lib/codemode.py, which tests/codemode/record.sh puts on PYTHONPATH: a
# tool call answers from fixtures.json, as tests/codemode/run.mjs's tools do in code mode.
import json
import os

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures.json"), encoding="utf-8") as _file:
    _FIXTURES = json.load(_file)


def call(name: str, payload: str) -> str:
    answers = _FIXTURES[name]
    return answers.get(payload, answers["*"])
