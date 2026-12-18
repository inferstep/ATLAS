# ADR 0025: The proxy checks tool arguments with santhosh-tekuri/jsonschema

Status: Accepted 2026-12. RFC: [#1397](https://github.com/inferstep/ATLAS/issues/1397)

## Context
A coding client sends a JSON Schema for the parameters of each tool. A local model sometimes sends a
tool call with a missing field, an extra field or a cut argument object (#217). The form gate of
[#1141](https://github.com/inferstep/ATLAS/issues/1141) must find these calls before the endpoint
selects a candidate. To find them, the proxy must evaluate the schema that the client sent.

The schemas in real client requests use Draft 2020-12, nested objects with their own `required`
lists, and local `$ref` references to `$defs`. A check that reads only the top level misses a
missing field one level down.

[#1349](https://github.com/inferstep/ATLAS/pull/1349) added the validator. It is the first
third-party Go module of the proxy. A new dependency needs a request for comment (RFC) and an ADR.
#1349 recorded the choice in its description, by Part 8, section 8.9 of the 4.0 plan, and merged
into `dev` on 2026-12-10. The RFC #1397 then gave the 7-day comment period, from 2026-12-11 16:03 UTC
to 2026-12-18 16:04 UTC. Nobody posted a comment or an alternative.

Three ways to do the check were compared:

1. **Write the rules in the proxy.** No new module. But the proxy must then implement and test
   Draft 2020-12 itself: `required` at each depth, `$ref` and `$defs`, `anyOf` and `oneOf`, `enum`,
   number and length limits, `pattern` and `additionalProperties`. A partial validator refuses
   valid calls or accepts calls that the client then refuses.
2. **Use `github.com/santhosh-tekuri/jsonschema/v6`.** It supports Draft 2020-12 and local
   references, its loader can be switched off, and it adds one indirect module.
3. **Use another Go validator.** `xeipuuv/gojsonschema` supports drafts 4, 6 and 7 only.
   `google/jsonschema-go` v0.4.4 (MIT) supports Draft 2020-12, refuses remote references by default
   and needs no other module at run time, but it is a v0 release and nobody measured it on the
   replay. `kaptinlin/jsonschema` v0.9.14 (MIT) supports Draft 2020-12, but it needs Go 1.27.4,
   loads `http` and `https` references unless its loaders are removed, and brings about a dozen
   modules.

## Decision
The proxy checks tool arguments with `github.com/santhosh-tekuri/jsonschema/v6`.

1. `services/proxy/go.mod` pins `github.com/santhosh-tekuri/jsonschema/v6` v6.0.3 directly and
   `golang.org/x/text` v0.34.0 indirectly. Their licenses are Apache-2.0 and BSD-3-Clause.
2. The compiler in `services/proxy/internal/gates/form.go` sets Draft 2020-12 as the default draft.
3. The compiler calls `UseLoader(nil)`. The library then resolves a reference only inside the tool
   definition and its embedded metaschemas. A `file://` or `https://` reference fails, and the gate
   refuses the definition. So a schema from a client cannot make the proxy read a file or open a
   network connection. `TestFormDefinitions` tests both references.
4. The gate checks `required` at each depth and local `$ref` references. The replay case
   `/questions/0/options/0/description` in `internal/gates/testdata/cases.json` tests a nested
   required field, and `TestFormLocalReference` tests a local reference.
5. The gate does not call `AssertFormat`. So `format` stays an annotation, and the gate does not
   check it.

On the private replay of 810 captured replies, the gate agreed with labels from Python jsonschema
4.26.0. It accepted all 689 valid calls and flagged the 3 cut calls and the 29 empty replies.

## Consequences
- The proxy has two more modules to watch for advisories. Dependabot updates `/services/proxy`
  weekly, and the dependency review checks each pull request. `.github/dependency-review-config.yml`
  allows both licenses, and `docs/project/THIRD_PARTY_NOTICES.md` names both modules.
- One person maintains the library. If it stops getting fixes, the proxy can fork it or replace it,
  because only `form.go` and `schema.go` of `internal/gates` import it outside the tests.
  `google/jsonschema-go` is the first replacement to measure on the replay.
- A replacement must show the same replay results, a way to switch off external loading, and no
  more dependencies.
- A change of the validator, the draft or the loader needs a new RFC and a later ADR.
