"""Compare the EPCIS events captured with the same events read back from OpenEPCIS.

Per event (matched by eventID):
  - RDF: each event's graph, built with GS1's context, is compared as a graph (blank
    nodes isomorphic; xsd:dateTime and xsd:dateTimeStamp compared as instants), so a
    different JSON spelling of the same meaning is not a difference;
  - identifiers: eventID, EPCs, locations, sources and destinations returned unchanged;
  - JSON: members whose spelling differs are listed (information, not a failure).
`recordTime` is the receiving system's own capture time (EPCIS 2.0 7.4.1) and is
listed, not compared.

Then the planted changes: five copies of the read-back, each with one change to one
event's meaning (a business step, an EPC's serial, a location, a dropped disposition,
the event time one second later). Each must be reported as a difference, or the
comparison is not able to see one and the run fails.

usage: python -I scripts/epcis_compare.py <epcis-context.jsonld> <captured.jsonld> <readback.jsonld> <report.json>
"""
import copy
import datetime
import json
import sys
from pathlib import Path

from pyld import jsonld
from rdflib import Graph, Literal
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import XSD

CONTEXT_URLS = {
    "https://ref.gs1.org/standards/epcis/2.0.0/epcis-context.jsonld",
    "https://ref.gs1.org/standards/epcis/epcis-context.jsonld",
}
IDENTIFIERS = ("eventID", "epcList", "inputEPCList", "outputEPCList", "parentID", "childEPCs",
               "bizLocation", "readPoint", "sourceList", "destinationList")


def events(doc):
    body = doc["epcisBody"]
    return body.get("eventList") or body["queryResults"]["resultsBody"]["eventList"]


def graph(event, ctx):
    data = jsonld.to_rdf({"@context": ctx, **event}, {"format": "application/n-quads"})
    g, out = Graph().parse(data=data, format="nquads"), Graph()
    for s, p, o in g:
        if isinstance(o, Literal) and o.datatype in (XSD.dateTime, XSD.dateTimeStamp):
            v = datetime.datetime.fromisoformat(str(o).replace("Z", "+00:00"))
            o = Literal(v.astimezone(datetime.timezone.utc).isoformat(), datatype=o.datatype)
        out.add((s, p, o))
    return out


def compare(sent_doc, back_doc):
    back = {e["eventID"]: e for e in events(back_doc)}
    rows = []
    for s in events(sent_doc):
        b = back.get(s["eventID"])
        if b is None:
            rows.append({"eventID": s["eventID"], "type": s["type"], "returned": False, "same": False})
            continue
        b_cmp = {k: v for k, v in b.items() if k != "recordTime"}
        gs, gb = to_isomorphic(graph(s, sent_doc["@context"])), to_isomorphic(graph(b_cmp, back_doc["@context"]))
        _, only_s, only_b = graph_diff(gs, gb)
        ids = {k: s[k] == b.get(k) for k in IDENTIFIERS if k in s}
        rows.append({
            "eventID": s["eventID"], "type": s["type"], "returned": True,
            "same": gs == gb and all(ids.values()),
            "rdfTriples": len(gs), "rdfGraphsIsomorphic": gs == gb,
            "identifiersReturnedUnchanged": ids,
            "jsonMembersSpelledDifferently": sorted(k for k in set(s) | set(b_cmp) if s.get(k) != b_cmp.get(k)),
            "recordTimeAddedByReceiver": b.get("recordTime"),
            "onlyInSent": sorted(" ".join(t.n3() for t in tr) for tr in only_s),
            "onlyInReturned": sorted(" ".join(t.n3() for t in tr) for tr in only_b),
        })
    return rows


def plant(doc, name):
    d = copy.deepcopy(doc)
    evs = events(d)
    obj = next(e for e in evs if e.get("epcList") and e.get("disposition"))
    if name == "changed-bizstep":
        obj["bizStep"] = next(b for b in ("https://ref.gs1.org/cbv/BizStep-receiving", "https://ref.gs1.org/cbv/BizStep-shipping")
                              if b != obj.get("bizStep"))
    elif name == "changed-epc-serial":
        obj["epcList"] = [obj["epcList"][0][:-1] + "9"]
    elif name == "changed-location":
        target = next(e for e in evs if e.get("bizLocation"))
        target["bizLocation"] = {"id": "https://id.gs1.org/414/9506000134999"}
        obj = target
    elif name == "dropped-disposition":
        obj.pop("disposition")
    elif name == "event-time-plus-1s":
        t = datetime.datetime.fromisoformat(obj["eventTime"].replace("Z", "+00:00")) + datetime.timedelta(seconds=1)
        obj["eventTime"] = t.isoformat().replace("+00:00", "Z")
    if d == doc:
        raise SystemExit(f"control {name} changed nothing: fix the control")
    return d, obj["eventID"]


def main() -> int:
    ctx_path, sent_path, back_path, out = sys.argv[1:5]
    ctx = json.loads(Path(ctx_path).read_text(encoding="utf-8"))
    jsonld.set_document_loader(lambda url, options=None: {
        "contentType": "application/ld+json", "contextUrl": None, "documentUrl": url, "document": ctx,
    } if url in CONTEXT_URLS else (_ for _ in ()).throw(RuntimeError(f"refusing to fetch {url}")))
    sent = json.loads(Path(sent_path).read_text(encoding="utf-8"))
    back = json.loads(Path(back_path).read_text(encoding="utf-8"))

    rows = compare(sent, back)
    unexpected = sum(0 if r["same"] else 1 for r in rows)
    for r in rows:
        print(f"{'ok  ' if r['same'] else 'FAIL'} {r['type']:20} {r['eventID']} "
              f"isomorphic={r.get('rdfGraphsIsomorphic')} identifiers unchanged={all(r.get('identifiersReturnedUnchanged', {}).values())} "
              f"spelled differently={r.get('jsonMembersSpelledDifferently')}")

    controls = []
    for name in ("changed-bizstep", "changed-epc-serial", "changed-location", "dropped-disposition", "event-time-plus-1s"):
        planted, event_id = plant(back, name)
        flagged = [r["eventID"] for r in compare(sent, planted) if not r["same"]]
        ok = flagged == [event_id]
        unexpected += 0 if ok else 1
        controls.append({"control": name, "changedEvent": event_id, "eventsReportedDifferent": flagged, "asExpected": ok})
        print(f"{'ok  ' if ok else 'FAIL'} control {name:22} reported different: {len(flagged)} event(s), expected the changed one")

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps({"events": rows, "controls": controls, "unexpected": unexpected}, indent=2) + "\n",
                         encoding="utf-8")
    print(f"\n{len(rows)} events and {len(controls)} controls, {unexpected} not as expected")
    return 1 if unexpected else 0


if __name__ == "__main__":
    sys.exit(main())
