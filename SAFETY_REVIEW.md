# John Smythe paid-report safety review

Prepared 19 October 2026 from GitHub `brainyelephant1001/johnsmythe-archive`,
main commit `98a5becddc0cf4bfd4943abdac51ef5c297be0d7`.
This is a local working review copy obtained through the GitHub connector.
The live service, GitHub main, payments and deployment configuration were not changed.

## Concrete changes

- `report_safety.py`: exact publisher/HTTPS host checks; rejects deceptive hosts,
  credentials, unexpected ports and homepage-only locators. Records a SHA-256
  digest of each evidence snapshot for reproducibility. Explicitly leaves source
  content unverified: a legitimate locator is insufficient to authenticate text.
- Reuses the existing transparent relevance calculation, flags scores below 35
  and missing substantive evidence. This threshold is a review heuristic.
- Flags missing, invalid, future and over-one-year-old publication dates.
  Legislation always requires a separate check of current/amended/repealed status.
  Historical sources are retained; age warnings do not mean they are irrelevant.
- Checks explicit claim citations against substantive evidence text, rejecting
  nonexistent IDs, invented quotes and claims absent from the cited quote.
  Verbatim matches remain `excerpt_match_needs_review`, never verified findings.
- Missing claim inventories, empty evidence and known source outages are flagged.
  Human review is mandatory for every draft. No approval or release switch exists.
- `server.py`: adds server-computed paid-draft safety metadata to free research;
  explicitly blocks the new paid-report and checkout routes and exports labelled
  paid. Free search, static pages, feedback and ordinary exports remain available.
- `review_paid_draft.py`: local-only assessment tool for explicit draft claims.
  Output files are created exclusively to avoid overwriting prior review records.

## Validation

41 unittest cases now pass across the safety, launch, order and sandbox-checkout suites, covering source/publisher mismatch, malicious URLs,
date and relevance warnings, missing evidence, unsupported claims, mandatory
review, reproducible digests, homepage/JavaScript, free research, JSON/Word/PDF
downloads, source outages and blocked paid/payment routes.
Source retrieval and tester database writes are mocked in regression tests;
live upstream availability and database connectivity were not tested.

Run from this directory after installing `requirements.txt`:

```powershell
python -m unittest -v test_report_safety
python -m unittest -v test_sole_trader_launch test_order_store
python -m unittest -v test_sandbox_checkout
python review_paid_draft.py sample_paid_draft.json my-review.json
```

For this workspace, test dependencies are already installed in `.test-deps`.
Set `PYTHONPATH` to that directory when using the bundled Python runtime.

## Review limits and remaining release work

This is a conservative first safety layer, not independent source authentication
or automated fact checking. Source text is still retrieved discovery material.
Digests detect snapshot differences, not upstream authenticity. No arbitrary URLs
are fetched by these checks. Relevance is keyword based, and quote matching does
not establish truth, context, causation or semantic entailment.

A reviewer must reconcile every report sentence with the claim inventory, inspect
the actual official documents, resolve warnings and check current source status.
The present free export route still accepts browser-supplied content as it did
before; it must not become a paid-delivery or approval boundary. Labelling content
free cannot establish that it is safe or approved. A future paid release requires
server-stored immutable reports, authenticated reviewers and version-bound
approvals, plus independent retrieval/content verification and complete coverage
checks. Parliament discovery currently returns an empty list on some failures,
so such failures cannot yet be distinguished from no results here.

No deployment, merge, live payment integration or paid delivery has occurred.
The owner has authorised preparation and subsequently approved the supplied
business address for customer-facing legal details. No deployment has occurred.
Review this code before integrating it into the live service.

Saved drafts are now wired into the local request page, with tab-scoped access,
quote display and corrections. Sandbox checkout/webhook handling is implemented
but not verified against an actual Stripe account. Provider responses are mocked
in tests; signature tests exercise the real SDK. All live payment routes remain
blocked. See SOLE_TRADER_LAUNCH.md for exact boundaries and remaining launch work.
