# Battery passports in the Commission's DPP data model

The European Commission publishes the data model that the EU DPP Registry checks
battery passports against: the *DPP Registry semantic package*, core + batteries
1.0.0, with a JSON Schema per access tier and battery subgroup and SHACL shapes for
the same. It is in [`../third_party/commission-dpp-semantic-package-1.0.0/`](../third_party/commission-dpp-semantic-package-1.0.0/),
unmodified, with its source and SHA-256 in `SOURCE.txt`.

## The documents

[`documents/`](documents/) holds five passports, each in the four access tiers the
Commission defines (`pub`, the public view; `res1`–`res3`, the restricted views) and
as one merged document:

| Passport | Subgroup | What it is |
|---|---|---|
| `seed-ev` | `evb` (electric vehicle) | The values of the public EV demo passport |
| `seed-lmt` | `lmt` (light means of transport) | The values of the public LMT demo passport |
| `full-evb`, `full-lmt`, `full-ind` | `evb`, `lmt`, `ind` (industrial) | A passport carrying every field the Commission's schemas define for the subgroup |

They are written by TracePass's own transform from passport data to the Commission's
model, the same code that serves live passports, and exported here whenever that code
changes. Values are invented; identifiers use GS1's example range and `example.com`.

The daily run also fetches the two public demo passports, [EV](https://id.tracepass.eu/01/99999999999997/21/6B27A0000001)
and [LMT](https://id.tracepass.eu/01/99999999999997/21/6B27A0000002), as JSON, exactly
as any visitor's client receives them (the `pub` tier), and checks them the same way.

## The checks

1. **JSON Schemas** ([`scripts/commission-json-schema.mjs`](../scripts/commission-json-schema.mjs)):
   ajv, JSON Schema draft 2020-12, all errors, formats checked, on the Commission's
   unmodified schema files. Every per-tier document, the live demos and the Commission's
   own samples must be valid. The package has no schema for a merged document; the
   SHACL shapes cover those.
2. **SHACL shapes** ([`scripts/commission_shacl.py`](../scripts/commission_shacl.py)):
   pySHACL, run without inference and again with RDFS inference. Every document, the
   live demos and the Commission's own samples must conform. The script header explains
   how the JSON documents are read as RDF using the package's own contexts.

## The planted defects

[`scripts/commission_controls.py`](../scripts/commission_controls.py) writes copies of
two documents (`seed-lmt`, `full-ind`), each with one defect, on every run:

| Defect | Must be caught by |
|---|---|
| manufacturer identification removed | SHACL, naming `manufacturerIdentification` |
| granularity not in the Commission's vocabulary | SHACL, naming `granularity` |
| a member the model does not define | SHACL, naming it (the JSON Schemas are open and allow it, which the run also checks) |
| impossible last-update date | SHACL, naming `lastUpdate`; the JSON Schema too |
| last-update date removed | the JSON Schema |
| subgroup content specification removed | SHACL, naming `contentSpecificationIds` |
| battery chemistry not in the Commission's vocabulary | SHACL, naming `batteryChemistry` |
| battery status removed | SHACL, naming `batteryStatus` |
| a language tag without a region (`en` instead of `en-IE`) | SHACL, rule SEM-COM-MSG-012 |

The two validators catch different defects, which is why both run.
