"""Write the planted-defect copies of the Commission-model documents.

Each copy carries exactly one known defect. Every validation run must reject every
copy, and for the right reason: `expect` names the property a reported problem must
point at, or the Commission rule code it must carry. A validator that silently stops checking would pass a copy, and the run
fails when it does.

The copies are written fresh on every run from the current documents, so they never
drift from them.

usage: python -I scripts/commission_controls.py <documents dir> <out dir>
"""
import copy
import json
import sys
from pathlib import Path

BASE = "https://repository.product-passport.ec.europa.eu/"

# Sources: one LMT demo passport and one industrial passport with every field.
SOURCES = {"seed-lmt": "lmt", "full-ind": "ind"}


def first_language_to_bare_en(doc):
    value = doc.get("extinguishingAgent")
    if not isinstance(value, dict) or not value:
        raise SystemExit("control lang-tag-en: the source has no language map on extinguishingAgent")
    doc["extinguishingAgent"] = {"en": next(iter(value.values()))}


# name -> (mutation, the property a SHACL result must name, or the Commission rule code
# it must carry where the shape reports the value itself rather than a property)
SHACL_DEFECTS = {
    "no-manufacturer": (lambda d: d.pop("manufacturerIdentification"), "manufacturerIdentification"),
    "bad-granularity": (lambda d: d.__setitem__("granularity", BASE + "core/vocabs/granularity-level#bogus"), "granularity"),
    "unknown-key": (lambda d: d.__setitem__("tracepassExtra", "x"), "tracepassExtra"),
    "bad-lastupdate": (lambda d: d.__setitem__("lastUpdate", "2026-13-45"), "lastUpdate"),
    "no-subgroup-spec": (
        lambda d: d.__setitem__("contentSpecificationIds", [c for c in d["contentSpecificationIds"] if "/subgroup/" not in c]),
        "contentSpecificationIds",
    ),
    "bad-chemistry": (
        lambda d: d.__setitem__("batteryChemistry", [BASE + "product/batteries/vocabs/battery-chemistry#unobtainium"]),
        "batteryChemistry",
    ),
    "no-battery-status": (lambda d: d.pop("batteryStatus"), "batteryStatus"),
    "lang-tag-en": (first_language_to_bare_en, "SEM-COM-MSG-012"),
}

# The JSON Schemas are open: a member they do not list is allowed. So the unknown
# member is expected to PASS the JSON Schema and fail only the SHACL shapes.
SCHEMA_DEFECTS = {
    "missing-lastUpdate": (lambda d: d.pop("lastUpdate"), "invalid"),
    "bad-lastupdate": (lambda d: d.__setitem__("lastUpdate", "2026-13-45"), "invalid"),
    "unknown-member": (lambda d: d.__setitem__("tracepassExtra", "x"), "valid"),
}


def main() -> int:
    docs, out = Path(sys.argv[1]), Path(sys.argv[2])
    manifest = {"shacl": [], "schema": []}
    for source, subgroup in SOURCES.items():
        merged = json.loads((docs / f"{source}.merged.json").read_text(encoding="utf-8"))
        pub = json.loads((docs / f"{source}.pub.json").read_text(encoding="utf-8"))
        for name, (mutate, prop) in SHACL_DEFECTS.items():
            d = copy.deepcopy(merged)
            mutate(d)
            path = out / "shacl" / f"{source}.{name}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
            manifest["shacl"].append({"file": str(path), "subgroup": subgroup, "tier": "all", "expect": prop})
        for name, (mutate, outcome) in SCHEMA_DEFECTS.items():
            d = copy.deepcopy(pub)
            mutate(d)
            path = out / "schema" / f"{source}.pub.{name}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
            manifest["schema"].append({"file": str(path), "subgroup": subgroup, "tier": "pub", "expect": outcome})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(manifest['shacl'])} SHACL and {len(manifest['schema'])} JSON Schema controls to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
