"""Validate battery documents against the European Commission's SHACL shapes
(DPP Registry semantic package, core + batteries 1.0.0), with pySHACL.

Runs, and checks the outcome of, three sets:
  1. the Commission's own sample documents (`tests/conforms`): must conform;
  2. the documents under test (`commission/documents`, plus any extra given with
     --extra): must conform;
  3. the planted-defect controls (`commission_controls.py`): each must NOT conform,
     and a reported problem must name the property its defect touches (or carry
     the Commission rule code the control names).
Any other outcome fails the run (exit 1).

How the documents are read (the package's documents carry no JSON-LD context):
the package's own contexts are inlined in the order core -> batteries -> subgroup
(their relative "@import" is resolved locally, no network), and "@type"
"dpp:DigitalProductPassport", the class every shape targets, is added. The SKOS
vocabularies are added to the data graph because the shapes' SPARQL constraints
look concepts up there. A restricted-tier document carries no header, so for a
single restricted tier the core header shape is deactivated. Nothing in the
Commission's files is changed.

usage: python -I scripts/commission_shacl.py --pkg <package dir> --documents <dir>
         --controls <manifest.json> --inference none|rdfs --out <report.json>
         [--extra <file>:<subgroup>:<tier> ...]
"""
import argparse
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, SKOS

SH = Namespace("http://www.w3.org/ns/shacl#")
SUBGROUP = {"seed-ev": "evb", "seed-lmt": "lmt", "full-evb": "evb", "full-lmt": "lmt", "full-ind": "ind"}
TIERS = ["pub", "res1", "res2", "res3"]


def load_ctx(path: Path) -> dict:
    ctx = dict(json.loads(path.read_text(encoding="utf-8"))["@context"])
    ctx.pop("@import", None)
    return ctx


def context_for(pkg: Path, sg: str | None) -> list:
    ctx = [load_ctx(pkg / "core/1.0.0/contexts/core-context.jsonld")]
    if sg is not None:
        ctx.append(load_ctx(pkg / "product/batteries/1.0.0/contexts/batteries-context.jsonld"))
        if sg != "none":
            ctx.append(load_ctx(pkg / f"product/batteries/subgroup/{sg}/1.0.0/contexts/{sg}-context.jsonld"))
    return ctx


def shape_files(pkg: Path, sg: str | None, tier: str) -> list[Path]:
    files = [pkg / "core/1.0.0/shapes/core-shapes.ttl", pkg / "core/1.0.0/shapes/common-shapes.ttl"]
    if sg is None:
        return files
    for t in TIERS if tier == "all" else [tier]:
        files.append(pkg / f"product/batteries/1.0.0/shapes/{t}-batteries-shapes.ttl")
        if sg != "none":
            files.append(pkg / f"product/batteries/subgroup/{sg}/1.0.0/shapes/{t}-{sg}-shapes.ttl")
    return files


class Validator:
    def __init__(self, pkg: Path, inference: str):
        self.pkg, self.inference = pkg, inference
        self.vocab = Graph()
        for f in sorted(pkg.glob("core/1.0.0/vocabs/*.ttl")) + sorted(pkg.glob("product/batteries/1.0.0/vocabs/*.ttl")):
            self.vocab.parse(f, format="turtle")
        self.codes = {}
        for s in self.vocab.subjects(SKOS.notation, None):
            label = self.vocab.value(s, SKOS.prefLabel) or self.vocab.value(s, SKOS.definition)
            if label is not None:
                self.codes[str(self.vocab.value(s, SKOS.notation))] = str(label)
        self._shapes = {}

    def shapes(self, sg, tier):
        key = (sg, tier)
        if key not in self._shapes:
            g = Graph()
            for f in shape_files(self.pkg, sg, tier):
                g.parse(f, format="turtle")
            if tier in ("res1", "res2", "res3"):
                core = URIRef("https://repository.product-passport.ec.europa.eu/core/shapes/core-shapes")
                g.add((core, SH.deactivated, Literal(True)))
            self._shapes[key] = g
        return self._shapes[key]

    def run(self, doc_path: Path, sg, tier) -> dict:
        doc = json.loads(doc_path.read_text(encoding="utf-8"))
        wrapped = OrderedDict([("@context", context_for(self.pkg, sg)), ("@type", "dpp:DigitalProductPassport")])
        wrapped.update((k, v) for k, v in doc.items() if k not in ("@context", "@type"))
        data = Graph()
        data.parse(data=json.dumps(wrapped), format="json-ld")
        for t in self.vocab:
            data.add(t)
        conforms, rg, _ = validate(
            data, shacl_graph=self.shapes(sg, tier), inference=self.inference,
            advanced=True, allow_warnings=True, meta_shacl=False,
        )
        results = []
        for r in rg.subjects(RDF.type, SH.ValidationResult):
            msgs = [str(m) for m in rg.objects(r, SH.resultMessage)]
            code = next((m for m in msgs if re.match(r"^SEM-", m)), None)
            results.append({
                "path": str(rg.value(r, SH.resultPath) or ""),
                "component": str(rg.value(r, SH.sourceConstraintComponent) or "").rsplit("#", 1)[-1],
                "value": None if rg.value(r, SH.value) is None else str(rg.value(r, SH.value)),
                "messages": msgs,
                "code": code,
                "codeText": self.codes.get(code) if code else None,
            })
        return {"conforms": conforms, "violations": results}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--documents", required=True)
    ap.add_argument("--controls", required=True)
    ap.add_argument("--inference", default="none", choices=["none", "rdfs"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--extra", action="append", default=[])
    a = ap.parse_args()
    pkg = Path(a.pkg)
    v = Validator(pkg, a.inference)

    cases = []  # (set, path, subgroup, tier, expectation)
    cases.append(("commission-sample", pkg / "core/1.0.0/tests/conforms/core.json", None, "all", "conforms"))
    for t in TIERS:
        cases.append(("commission-sample", pkg / f"product/batteries/1.0.0/tests/conforms/{t}-batteries.json", "none", t, "conforms"))
    for sg in ("evb", "lmt", "ind"):
        d = pkg / f"product/batteries/subgroup/{sg}/1.0.0/tests/conforms"
        cases.append(("commission-sample", d / f"batteries-{sg}.json", sg, "all", "conforms"))
        for t in TIERS:
            cases.append(("commission-sample", d / f"{t}-batteries-{sg}.json", sg, t, "conforms"))
    for f in sorted(Path(a.documents).glob("*.json")):
        name, tier = f.name.rsplit(".", 2)[0], f.name.rsplit(".", 2)[1]
        cases.append(("document", f, SUBGROUP[name], "all" if tier == "merged" else tier, "conforms"))
    for spec in a.extra:
        path, sg, tier = spec.rsplit(":", 2)
        cases.append(("live", Path(path), sg, tier, "conforms"))
    for c in json.loads(Path(a.controls).read_text(encoding="utf-8"))["shacl"]:
        cases.append(("control", Path(c["file"]), c["subgroup"], c["tier"], "fails:" + c["expect"]))

    report, unexpected = [], 0
    for kind, path, sg, tier, expect in cases:
        r = v.run(path, sg, tier)
        if expect == "conforms":
            ok = r["conforms"]
        else:
            prop = expect.split(":", 1)[1]
            ok = (not r["conforms"]) and any(
                x["path"].rsplit("/", 1)[-1].rsplit("#", 1)[-1] == prop
                or (x["value"] or "").rsplit("#", 1)[-1] == prop
                or x["code"] == prop
                for x in r["violations"]
            )
        unexpected += 0 if ok else 1
        report.append({"set": kind, "file": path.name, "subgroup": sg, "tier": tier, "expected": expect,
                       "asExpected": ok, **r})
        mark = "ok  " if ok else "FAIL"
        print(f"{mark} {kind:17} {path.name:42} sg={sg} tier={tier:5} conforms={r['conforms']} "
              f"violations={len(r['violations'])} expected={expect}")
        if not ok:
            for x in r["violations"]:
                print(f"       {x['path']} {x['component']} {x['code'] or ''} {x['codeText'] or ''} value={x['value']}")

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({
        "validator": "pySHACL (advanced, no meta-SHACL)", "inference": a.inference,
        "package": "European Commission DPP Registry semantic package, core + batteries 1.0.0",
        "cases": len(report), "unexpected": unexpected, "results": report,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"\n{len(report)} cases, {unexpected} not as expected (inference={a.inference})")
    return 1 if unexpected else 0


if __name__ == "__main__":
    sys.exit(main())
