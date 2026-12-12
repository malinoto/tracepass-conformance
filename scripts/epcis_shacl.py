"""Validate the EPCIS document under test against GS1's EPCIS 2.0 SHACL shapes
(pySHACL), then each planted-defect control (`epcis_controls.py`), which must have
its expected outcome. Any other outcome fails the run (exit 1).

GS1's context is read from the downloaded, hash-checked copy (no other network
access). JSON-LD is turned into RDF with pyld, a W3C JSON-LD 1.1 processor: rdflib's
own parser drops the scoped "type" term inside sourceList and destinationList, and
GS1's own examples then fail.

A defect in GS1's shapes file is worked around in memory, never in the file: 21
shapes are typed sh:NodeShape yet carry sh:path, which SHACL does not allow
(SHACL 2.1.3 and 2.3), so a strict engine refuses the graph. They are retyped as
sh:PropertyShape, and the sh:node references to them become sh:property. The report
states how many were changed.

usage: python -I scripts/epcis_shacl.py <epcis-context.jsonld> <epcis-shacl.ttl> <sent.jsonld> <controls manifest> <report.json>
"""
import json
import sys
from pathlib import Path

from pyld import jsonld
from pyshacl import validate
from rdflib import RDF, Graph, Namespace

SH = Namespace("http://www.w3.org/ns/shacl#")
CONTEXT_URLS = {
    "https://ref.gs1.org/standards/epcis/2.0.0/epcis-context.jsonld",
    "https://ref.gs1.org/standards/epcis/epcis-context.jsonld",
}


def main() -> int:
    ctx_path, shapes_path, sent_path, manifest_path, out = sys.argv[1:6]
    ctx = json.loads(Path(ctx_path).read_text(encoding="utf-8"))

    def loader(url, options=None):
        if url in CONTEXT_URLS:
            return {"contentType": "application/ld+json", "contextUrl": None, "documentUrl": url, "document": ctx}
        raise RuntimeError(f"refusing to fetch {url}")

    jsonld.set_document_loader(loader)

    shapes = Graph().parse(shapes_path, format="turtle")
    retyped = [s for s in shapes.subjects(RDF.type, SH.NodeShape) if (s, SH.path, None) in shapes]
    for s in retyped:
        shapes.remove((s, RDF.type, SH.NodeShape))
        shapes.add((s, RDF.type, SH.PropertyShape))
    rewritten = 0
    for s in set(o for o in shapes.objects(None, SH.node) if (o, SH.path, None) in shapes):
        for x in list(shapes.subjects(SH.node, s)):
            shapes.remove((x, SH.node, s))
            shapes.add((x, SH.property, s))
            rewritten += 1

    def run(path):
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        g = Graph().parse(data=jsonld.to_rdf(doc, {"format": "application/n-quads"}), format="nquads")
        conforms, rg, _ = validate(g, shacl_graph=shapes, inference="none", allow_warnings=True)
        found = []
        for r in rg.subjects(RDF.type, SH.ValidationResult):
            found.append({"path": str(rg.value(r, SH.resultPath) or ""),
                          "message": str(rg.value(r, SH.resultMessage) or "")})
        return conforms, len(g), found

    cases = [("document", sent_path, "conforms")]
    cases += [("control", c["file"], c["shacl"]) for c in json.loads(Path(manifest_path).read_text(encoding="utf-8"))]
    report, unexpected = [], 0
    for kind, path, expect in cases:
        conforms, triples, found = run(path)
        if expect == "conforms" or expect.startswith("passes:"):
            ok = conforms
        else:
            member = expect.split(":", 1)[1]
            ok = (not conforms) and any(v["path"].rsplit("/", 1)[-1].rsplit("#", 1)[-1] == member for v in found)
        unexpected += 0 if ok else 1
        report.append({"set": kind, "file": Path(path).name, "expected": expect, "conforms": conforms,
                       "triples": triples, "asExpected": ok, "violations": found})
        print(f"{'ok  ' if ok else 'FAIL'} {kind:8} {Path(path).name:32} conforms={conforms} violations={len(found)} expected={expect}")
        if not ok:
            for v in found:
                print(f"       {v['path']} {v['message'][:160]}")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps({
        "validator": "pySHACL with pyld (JSON-LD 1.1)", "shapes": "GS1 EPCIS 2.0 SHACL",
        "gs1ShapesWorkaround": {"nodeShapesWithPathRetyped": len(retyped), "nodeReferencesRewritten": rewritten},
        "cases": len(report), "unexpected": unexpected, "results": report,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"\n{len(report)} cases, {unexpected} not as expected "
          f"(GS1 shapes workaround: {len(retyped)} shapes retyped, {rewritten} references rewritten)")
    return 1 if unexpected else 0


if __name__ == "__main__":
    sys.exit(main())
