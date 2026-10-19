# John Smythe paid-report preview — release review

Prepared 19 October 2026. The existing free Flask service is
`john-smythe-research-v1` in the owner-confirmed Render workspace `My Workspace`.
The separate learning site shares this repository. Both follow `main` with
automatic deployment enabled. Do not merge this prototype to main as a paid
launch; its order/payment APIs are local review tools, disabled by default.

## Reviewable behaviour

- Both free-search and research-report pages have a shared service navigation.
  The reports link clearly says £9.99 and Preview; free search remains available.
- The saved-draft preview reopens in the same browser tab after refresh and
  navigation. Corrections preserve original requests. Changed requests invalidate
  prior quotes; different investigations are recorded separately without charging.
- Server-side quotes bind an exact scope, delivery date, request version and
  £9.99 price. Missing provider setup leaves the test-checkout button disabled.
- Stripe adapter rejects live credentials and live sessions. Session creation
  uses an idempotency key; verified webhooks re-fetch the session, validate exact
  amount/currency and order association, and deduplicate events. Paid test drafts
  remain behind human review and cannot release a report.
- Source safety checks distinguish official locators and matching excerpts from
  independently verified facts. Unknown evidence and claims always need review.
- Seller-details page uses only the details approved by the owner. Home-address
  disclosure approval has been recorded; no repeat permission request is needed.

## Validation

41 Python tests pass. Browser checks pass for static/page-only mode and actual
Flask-backed saved drafts, including switching between free and report pages.
Provider responses are mocked; webhook-signature verification uses the real
Stripe SDK. No real Stripe sandbox transaction has been run. Screenshots and
fixtures use synthetic requests. Local API tests use disposable databases.

## Items blocking a live paid launch

1. Production order persistence, authenticated customer recovery, retention,
   rate limiting and reviewer access. The current SQLite/loopback prototype is
   not a production customer-order service.
2. Working sandbox account access and a real provider sandbox round trip,
   including verified webhook delivery. The current chat cannot access Stripe.
3. Final scope, delivery, correction and cancellation terms and a privacy notice;
   recorded early-start consent and durable confirmations where applicable.
   The 14-day clarification window is proposed, not approved purchase wording.
4. A reviewed complete sample paid report with source/content checks resolved.
5. Sole-trader live Stripe activation, bank verification, reviewed live payment
   configuration and final owner approval of the deployable result.

No hosting plan, bank, tax registration or live payment setting was changed.
This draft review is a development checkpoint, not a ready-to-charge release.

## Private seller configuration

Seller details are loaded from environment/deployment configuration. The local
preview can load an ignored seller-private.json file. Public source contains no
hardcoded proprietor address or contact email. Public versions of the launch and
terms review documents use placeholders; locally recorded owner instructions
remain available privately. Upload approval initially rejected inclusion of the
personal details, so those details were removed from the public review content.
