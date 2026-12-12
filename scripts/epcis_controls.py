"""Write the planted-defect copies of the EPCIS document under test.

Each copy changes one member of the commissioning event (the ObjectEvent with action
ADD). The JSON Schema must reject every copy, naming the changed member. GS1's SHACL
shapes check fewer things than its JSON Schema: they must reject the copies they cover,
naming the member, and the three they do not cover are expected to pass and are listed
as limits of the shapes, so a change in either direction is noticed.

usage: python -I scripts/epcis_controls.py <sent.jsonld> <out dir>
"""
import copy
import json
import sys
from pathlib import Path

# name -> (mutation of the event, JSON Schema expectation, SHACL expectation)
DEFECTS = {
    "no-action": (lambda e: e.pop("action"), "invalid", "fails:action"),
    "bad-action": (lambda e: e.__setitem__("action", "MOVE"), "invalid", "fails:action"),
    "no-event-time": (lambda e: e.pop("eventTime"), "invalid", "fails:eventTime"),
    "event-time-not-a-time": (lambda e: e.__setitem__("eventTime", "yesterday"), "invalid", "passes:not covered by GS1's shapes"),
    "bizstep-not-a-uri": (lambda e: e.__setitem__("bizStep", "commissioning-x"), "invalid", "passes:not covered by GS1's shapes"),
    "epc-not-a-uri": (lambda e: e.__setitem__("epcList", ["SN-0002"]), "invalid", "passes:not covered by GS1's shapes"),
}


def main() -> int:
    src, out = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2])
    events = src["epcisBody"]["eventList"]
    index = next(i for i, e in enumerate(events) if e.get("type") == "ObjectEvent" and e.get("action") == "ADD")
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name, (mutate, schema_expect, shacl_expect) in DEFECTS.items():
        d = copy.deepcopy(src)
        mutate(d["epcisBody"]["eventList"][index])
        path = out / f"{name}.jsonld"
        path.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
        manifest.append({"file": str(path), "event": index, "schema": schema_expect, "shacl": shacl_expect})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(manifest)} EPCIS controls to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
