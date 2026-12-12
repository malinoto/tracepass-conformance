"""Turn the JSON reports in build/reports into a Markdown summary (the GitHub job
summary, and anyone reading a run). usage: python -I scripts/summary.py <reports dir>"""
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
out = []


def table(title, rows, cols):
    out.append(f"### {title}\n")
    out.append("| " + " | ".join(c for c, _ in cols) + " |")
    out.append("|" + "---|" * len(cols))
    for r in rows:
        out.append("| " + " | ".join(str(f(r)) for _, f in cols) + " |")
    out.append("")


for f in sorted(reports.glob("commission-json-schema.json")):
    r = json.loads(f.read_text())
    out.append(f"## Commission JSON Schemas: {r['cases'] - r['unexpected']} of {r['cases']} as expected\n\n{r['validator']}\n")
    table("Cases", r["results"], [("", lambda x: "✅" if x["asExpected"] else "❌"), ("set", lambda x: x["set"]),
          ("file", lambda x: f"`{x['file']}`"), ("subgroup", lambda x: x["subgroup"]), ("tier", lambda x: x["tier"]),
          ("result", lambda x: "valid" if x["valid"] else "invalid"), ("expected", lambda x: x["expected"])])
for f in sorted(reports.glob("commission-shacl-*.json")):
    r = json.loads(f.read_text())
    out.append(f"## Commission SHACL shapes, inference {r['inference']}: {r['cases'] - r['unexpected']} of {r['cases']} as expected\n")
    table("Cases", r["results"], [("", lambda x: "✅" if x["asExpected"] else "❌"), ("set", lambda x: x["set"]),
          ("file", lambda x: f"`{x['file']}`"), ("subgroup", lambda x: x["subgroup"]), ("tier", lambda x: x["tier"]),
          ("conforms", lambda x: x["conforms"]), ("violations", lambda x: len(x["violations"])), ("expected", lambda x: x["expected"])])
for name, title in (("epcis-json-schema.json", "GS1 EPCIS 2.0 JSON Schema"), ("epcis-shacl.json", "GS1 EPCIS 2.0 SHACL shapes")):
    f = reports / name
    if f.exists():
        r = json.loads(f.read_text())
        out.append(f"## {title}: {r['cases'] - r['unexpected']} of {r['cases']} as expected\n")
        table("Cases", r["results"], [("", lambda x: "✅" if x["asExpected"] else "❌"), ("set", lambda x: x["set"]),
              ("file", lambda x: f"`{x['file']}`"), ("expected", lambda x: x["expected"])])
f = reports / "epcis-roundtrip.json"
if f.exists():
    r = json.loads(f.read_text())
    q = json.loads((reports / "epcis-roundtrip-query.json").read_text()) if (reports / "epcis-roundtrip-query.json").exists() else {}
    out.append(f"## Round trip through OpenEPCIS: {'as expected' if r['unexpected'] == 0 else str(r['unexpected']) + ' not as expected'}\n")
    if q:
        m = q["matchAnyEpc"]
        out.append(f"Captured with rollback, job succeeded. Read back by eventID: {q['eqEventId']['returned']} of {q['eqEventId']['asked']}. "
                   f"`MATCH_anyEPC` on `{m['epc']}`: {m['returned']} events, {len(m['missing'])} missing.\n")
    table("Events", r["events"], [("", lambda x: "✅" if x["same"] else "❌"), ("type", lambda x: x["type"]),
          ("eventID", lambda x: f"`{x['eventID']}`"), ("graphs isomorphic", lambda x: x.get("rdfGraphsIsomorphic")),
          ("identifiers unchanged", lambda x: all(x.get("identifiersReturnedUnchanged", {}).values())),
          ("spelled differently", lambda x: ", ".join(x.get("jsonMembersSpelledDifferently", [])) or "none")])
    table("Planted changes (each must be reported)", r["controls"], [("", lambda x: "✅" if x["asExpected"] else "❌"),
          ("control", lambda x: x["control"]), ("events reported different", lambda x: len(x["eventsReportedDifferent"]))])
print("\n".join(out))
