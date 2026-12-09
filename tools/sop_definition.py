"""Read the small Lisp form used to declare PlayableRelay SOPs."""

import json
import re


class SopError(Exception):
    def __init__(self, code, detail, recovery):
        super().__init__(detail)
        self.code = code
        self.recovery = recovery


OPTIONS = {
    "build": set(),
    "test": {"test-name"},
    **{name: {"request"} for name in ("snapshot-asset-state", "reimport-static-mesh",
                                     "capture-gameplay", "record-actor-properties", "compare-actor-properties")},
    "find-object": {"name", "map"},
    "package-playtest": {"controls", "map"},
    "history": set(),
}
IDENTIFIER = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
TOKEN = re.compile(r'\s+|;[^\n]*|[()]|"(?:[^"\\]|\\.)*"|[^\s;()"]+')


def parse_sop(source):
    def invalid(detail):
        return SopError("sop_invalid", detail, "Correct the SOP and validate it again.")

    if len(source.encode()) > 32768:
        raise invalid("SOP exceeds 32 KiB.")
    forms = [[]]
    pos = 0
    for match in TOKEN.finditer(source):
        if match.start() != pos:
            raise invalid(f"Invalid token at character {pos}.")
        pos = match.end()
        value = match.group()
        if value.isspace() or value.startswith(";"):
            continue
        if value == "(":
            if len(forms) == 4:
                raise invalid("Nested calls are not supported.")
            child = []
            forms[-1].append(child)
            forms.append(child)
        elif value == ")":
            if len(forms) == 1:
                raise invalid("Unexpected closing parenthesis.")
            forms.pop()
        else:
            forms[-1].append(value)
    if pos != len(source) or len(forms) != 1 or len(forms[0]) != 1:
        raise invalid("Expected exactly one balanced (sop ...) form.")
    form = forms[0][0]
    if not isinstance(form, list) or len(form) < 4 or form[0] != "sop":
        raise invalid("Expected (sop name version (step id (action ...)) ...).")
    name, version = form[1:3]
    if not isinstance(name, str) or not IDENTIFIER.fullmatch(name) or not isinstance(version, str) or not re.fullmatch(r"[1-9][0-9]{0,5}", version):
        raise invalid("Expected a lowercase SOP identifier and positive integer version.")
    steps = []
    ids = set()
    for step in form[3:]:
        if not isinstance(step, list) or len(step) != 3 or step[0] != "step":
            raise invalid("Each step must contain one identifier and one action.")
        key, call = step[1:]
        if not isinstance(key, str) or not IDENTIFIER.fullmatch(key) or key in ids:
            raise invalid(f"Invalid or duplicate step identifier: {key}")
        ids.add(key)
        if not isinstance(call, list) or not call or not isinstance(call[0], str) or call[0] not in OPTIONS or len(call) % 2 != 1:
            raise invalid(f"Unknown action or invalid arguments in step {key}.")
        action = call[0]
        values = {}
        for option, literal in zip(call[1::2], call[2::2]):
            if not isinstance(option, str) or not option.startswith(":") or option[1:] not in OPTIONS[action] or option[1:] in values:
                raise invalid(f"Invalid or duplicate option {option} for {action}.")
            if not isinstance(literal, str) or not literal.startswith('"'):
                raise invalid(f"Expected a quoted value for {option}.")
            try:
                value = json.loads(literal)
            except ValueError as exc:
                raise invalid(f"Invalid string for {option}.") from exc
            if not value or len(value) > 300 or any(ord(c) < 32 for c in value):
                raise invalid(f"Invalid value for {option}.")
            values[option[1:]] = value
        if "request" in OPTIONS[action] and "request" not in values:
            raise invalid(action + " requires a project-relative :request JSON file.")
        if "test-name" in values and not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", values["test-name"]):
            raise invalid("Expected an exact dotted automation identifier.")
        if action == "find-object" and not values.get("name"):
            raise invalid("find-object requires :name.")
        steps.append({"id": key, "action": action, "options": values})
    if len(steps) > 32:
        raise invalid("SOP exceeds 32 steps.")
    return {"name": name, "version": int(version), "steps": steps}
