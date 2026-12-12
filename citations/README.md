# Field citations

The open DPP field specifications in
[`tracepass-dpp-schemas`](https://github.com/malinoto/tracepass-dpp-schemas) trace
each field to the EU act that mandates it. A field is marked `required` only when an
obligation that applies to the passport backs it, and each obligation carries a
verbatim quote of the act.

Its CI (`.github/workflows/check.yml`, running `npm run check` on every push and pull
request, and again before each npm release) checks, among other things:

- that `required` agrees with the recorded obligations: a required field without a
  passport obligation fails, and so does an optional field with one;
- that every quote occurs in the act's stored text (whitespace, quote marks and dashes
  normalised);
- that the cited article or annex exists in the act.

Its own self-test puts each kind of defect back into the real templates and asserts
it is caught.

**Example.** The battery field `batteryChemistry` cites Regulation (EU) 2023/1542,
Annex XIII point 1(a), with the quote "the chemistry;". Change one word of the quote,
to "the cell chemistry;", and the check fails with
`battery.batteryChemistry: quote not in 32023R1542 …`.

What this proves: each citation is real text of the act and agrees with the field's
required flag. What it cannot prove: that the cited provision is the right one for
the field. That part is human reading.

Reproduce: clone `tracepass-dpp-schemas`, `npm ci`, `npm run check`.
