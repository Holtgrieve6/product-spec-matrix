### TL;DR

- Join product observations through explicit product IDs and a small configured field list.
- Keep specification values and units as source strings, with every candidate linked to its page and observation time.
- Withhold a resolved value when units, values or markup disagree instead of selecting a silent winner.
- Inspect the original two-product matrix before connecting the optional HTML collector to approved pages.

A product overview and a manual may describe the same model using different units or revisions. A comparison table becomes easier to trust when the original statements remain available beside the joined result.

This repository builds that evidence table. It reads an explicit product ID from a supported page adapter, gathers configured fields and groups the observations into a matrix. The optional [Nstdata Crawl Python SDK](https://docs.nstdata.io/docs/sdks/python/overview) reader supplies HTML. Product joining, unit policy and conflict reporting are local implementation choices.

## Build the original specification matrix

The offline example contains two identified fictional products and two page-level review records.

Use Python 3.10 or later with the pinned dependencies. These setup commands are for macOS and Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The dependency installation, demonstration and test suite were executed. The actual installed SDK was checked against an original loopback HTTP fixture, including referenced HTML retrieval. Authenticated service collection has not been executed for this article.

Run the demo:

```bash
python matrix.py demo --out runs/demo
```

Its key results are:

```json
{"products": 2, "field_statuses": {"conflict": 1, "agreed": 4, "missing": 1}, "page_review_records": 2}
```

Open the committed [matrix report](examples/demo/matrix.md), [candidate records](examples/demo/matrix.json), [CSV view](examples/demo/matrix.csv) and [page review list](examples/demo/review.json). The original input includes two pages for one model, one page for a second model, an unidentified page and a failed observation.

The demo returns `0` when its deliberate workflow finishes. It preserves the conflict and missing field in the result rather than redefining them as successful comparisons.

## Define the identity and field boundary

The adapter requires exactly one `article.product` root with a nonempty `data-product-id` on each accepted page.

That ID is the join key. Product names, page titles and approximate text similarity are not used to infer identity. Choose IDs that distinguish meaningful variants and revisions; a shared marketing name is not enough to establish that two specifications are comparable.

[fields.json](fields.json) lists each field's simple key, display label and expected unit string. The example checks mass, power and material. An empty expected unit string explicitly represents a unitless text field.

For each field, the adapter locates the matching `data-spec` element and expects one `dd` value with a `data-unit` attribute. It reads the value as text. Inspect the target markup and change this adapter when its layout differs. [Beautiful Soup's parser documentation](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) describes the HTML tree and selection methods used here.

The field list is limited to 20 definitions. Duplicate definitions or unsafe field-key shapes stop the command before processing. A page may supply at most 20 occurrences of any configured field; duplicate occurrences remain ambiguous even when their text happens to agree.

## Preserve raw values before interpreting units

The matrix retains each observed value and unit without numeric coercion or automatic conversion.

The fictional first product has one source stating `420` with unit `g` and another stating `0.42` with unit `kg`. The result is a conflict. A human may recognize a possible conversion, but the code does not silently erase the difference in source representation or assume the conditions match.

A numeric equality can still conceal different measurement conditions, configurations or revisions. The [BIPM SI Brochure](https://www.bipm.org/en/publications/si-brochure) provides authoritative unit context; this small project does not implement a dimensional-analysis or metrology system.

If you later add conversions, keep the raw fields, conversion rule and assumptions beside any derived value. The current implementation deliberately leaves such interpretation to a separate reviewed step.

## Read the field states precisely

The state records whether the observed candidates can supply one literal value under the configured rule.

| State | Meaning |
|---|---|
| `agreed` | All observed candidates have identical value/unit strings and the unit matches the configuration |
| `conflict` | More than one distinct value/unit pair was observed |
| `missing` | No configured field occurrence was observed for that product |
| `unit_review` | One distinct candidate unit differs from the configured unit |
| `ambiguous_markup` | Duplicate occurrences, empty values or unclear value structure prevent resolution |

`agreed` also applies when there is only one acceptable candidate. It means no internal disagreement was observed, not independent corroboration or a guarantee that a manufacturer's statement is accurate.

Only `agreed` fields receive a top-level resolved value. All fields retain their candidate list, source URLs and capture times in JSON. A missing power field stays missing rather than becoming zero.

The report is a technical comparison aid. It does not compare prices, recommend a purchase or infer which source is authoritative.

## Reconcile a saved collection

Saved-input mode repeats the join from inspectable observations without another API call.

The [fixture manifest](fixtures/pages.json) includes task status, success, target HTTP status, truncation state, source URL, observation time, format and a relative HTML path. The loader accepts completed successful observations with known 2xx status and explicit non-truncation. Failed, empty or uncertain pages contribute review records.

The manifest and each content file are capped at 2 MiB, and a run accepts one to 20 observations. Paths must remain inside the manifest directory. The tool creates a new output directory and refuses to overwrite an existing matrix.

This command returns `2` because the original review cases remain:

```bash
python matrix.py build --manifest fixtures/pages.json --fields fields.json --out runs/recheck
```

Use JSON as the canonical record of raw strings. The CSV view is written with Python's [CSV writer](https://docs.python.org/3.12/library/csv.html), retains statuses and prefixes common formula-like display values with an apostrophe. That display policy is not a universal spreadsheet guarantee; import untrusted fields as text and retain the original JSON for programmatic use.

## Retrieve approved product pages

The optional collector requires your own Crawl API access and available credits.

Edit [urls.txt](urls.txt) with final direct-return pages you are authorized to collect and retain. The collector receives HTML and does not infer product identities or specifications. Adapt the selector contract first, then export `NSTDATA_API_TOKEN` in the terminal where the script will run. The collector does not automatically load `.env`.

The following commands use the live service for collection and consume account credits. The authenticated path remains unverified; begin with one approved page and inspect the saved observation before building a broader matrix:

```bash
python collect.py --urls urls.txt --out captures/specs-001
python matrix.py build --manifest captures/specs-001/pages.json --fields fields.json --out runs/specs-001
```

The SDK is pinned to 1.0.1. It reads inline or referenced HTML before closing the client, processes explicit URLs sequentially and preserves safe task evidence. The source URL is the configured request address, not a verified final document address after redirects.

## Check identity, ambiguity and output preservation

The tests exercise the rules that keep conflicting specifications visible.

```bash
python -m unittest discover -s tests -v
```

Core cases cover missing identities, leading zeroes, multiple product roots, missing units, duplicate field markup, literal unit retention and output preservation. The real SDK transport tests use a fictional local response and require loopback-port permission, with no production key.

Keep a matrix tied to its input observations and field configuration. When a source changes, build a new run and review its candidates before promoting any value into another system.

## FAQ

**Q: Does the tool identify matching models automatically?**

No. The adapter requires explicit product IDs. Include variant or revision distinctions in those IDs when they affect specifications.

**Q: Does it convert kilograms to grams?**

No. Values and unit labels remain literal source strings. Different pairs remain a conflict or unit-review state.

**Q: Does `agreed` mean two independent sources confirmed the value?**

No. A single acceptable candidate can be `agreed`. The state records internal consistency under the local rule.

**Q: Can a missing field be filled from another model?**

No. Missing fields remain attached to their own product ID and are not inferred from neighboring products.

**Q: Is the CSV the original data record?**

The JSON contains canonical raw strings and provenance. The CSV is a display-oriented view with its formula-prefix policy.

**Q: Can I inspect the example without a service account?**

Yes. View the committed matrix or run the local demo after installing the dependencies.
