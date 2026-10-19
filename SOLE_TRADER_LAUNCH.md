# John Smythe sole-trader launch preparation

Decision recorded 19 October 2026: prepare to sell as a sole trader under
John Smythe Research. Brainy Elephant is the owner's intended umbrella brand;
the former Brainy Elephant 1001 Ltd is not the seller for this preparation.
No company number or VAT registration has been assumed. No HMRC registration
or Stripe activation has been submitted.

## Confirmed owner instructions

- Sole trader: [configured legal seller name], trading as John Smythe Research.
- Customer contact email: [configured customer contact email].
- Report price: GBP 9.99 (999 pence); no recurring billing authorised.
- Delivery: as soon as reliably possible. This is not a fixed deadline; agree
  a specific delivery date for each accepted request before payment.
- On 19 October 2026 the owner explicitly approved using the supplied address
  in customer-facing business/legal details: [configured business address].
  This supersedes the earlier instruction to keep it unpublished. Shared HMO
  occupancy is not a guarantee of anonymity or evidence of permission for business use.

Still required: agreed scope and follow-up terms; approved delivery commitment
for each accepted order; completion and review of technical launch work.
Live charging remains blocked pending those items and Stripe verification.

Address disclosure is now authorised; do not ask for that permission again.
The seller-details page has been prepared locally. Nothing has been deployed.

## Low-cost first service

Begin with individually accepted, manually reviewed research reports. Confirm
that a question is within the service's coverage and agree the price and scope
before requesting payment. Keep free V1 searches available. Customer corrections
and relevant additions remain attached to the same report; a different topic
requires a separate quote. Correct the service's own errors free.

The request page now connects to saved local drafts when the local preview API
is enabled. It falls back to browser memory for a static preview. It is not a
live paid service and has no production customer account/recovery system yet.

## Stripe and bank setup

In the Stripe live Dashboard, complete activation as the business type matching
an individual/sole trader. Use the owner's actual legal details, and the trading
name where requested. Supply identity and bank details directly to Stripe.
The sandbox connection cannot accept real payments or pay out to a bank.
The current chat's available connector check still reports Stripe uninstalled;
do not assume the earlier OAuth redirect established usable access here.

Check that the bank account permits business use and that ownership details
match Stripe's requirements. No bank details or secret API keys belong in this
worksheet, source code or chat.

## Local order prototype completed

`order_store.py` persists draft requests and change histories in a local SQLite
file, stores access tokens hashed, checks ownership and rejects outdated edits.
The report price is fixed server-side at 999 pence. Corrections preserve the
original question; additions and new topics are recorded separately. No change
creates a charge. A reviewer can prepare an exact scope and future delivery-date
quote locally. Any request change invalidates its previous quote.

`order_preview.py` exposes a development-only API, registered but disabled by
default. To exercise it locally, set Flask configuration ORDER_PREVIEW_ENABLED
to True and ORDER_PREVIEW_DB to a dedicated absolute local file path before
starting the app. Only loopback requests are allowed. POST JSON to
`/api/order-preview` to create a draft; retain the returned access token securely.
GET `/api/order-preview/<id>` and POST `/api/order-preview/<id>/changes` use an
Authorization Bearer header. Change payloads require version, kind and details;
only corrections may replace question/scope. Never put tokens in URLs.

The page restores draft access after refresh using a tab-scoped access credential,
shows reviewer-prepared quotes, invalidates them after corrections and provides
an explicitly labelled test-checkout button when sandbox checkout is configured.
The local store is not ready for public deployment: it still needs production
persistence, customer account/recovery, retention and abuse controls.

## Sandbox checkout preparation

`sandbox_checkout.py` uses StripeClient and accepts only test-prefixed credentials
and sandbox Checkout Session IDs. It rejects live keys/events, nonlocal return
origins and non-Stripe checkout URLs. Price and currency are server-defined,
999 pence / GBP. No recurring payments, saved customer creation or automatic
tax collection are requested. Keys stay in environment/configuration only.

`order_preview.py` adds local test-checkout and webhook routes. Checkout requires
the current request version, quote ID and an explicit test acknowledgement.
Retries use the same persisted idempotency key and stable provider parameters.
An unresolved retry older than 23 hours is blocked pending provider review,
rather than risking another Checkout Session after the provider retry window.
The prototype allows one checkout attempt per order; expired sessions or
changed quotes need manual reconciliation, not an automatic second payment.

Webhook signatures are verified by the Stripe SDK before event processing. Both
checkout.session.completed and checkout.session.async_payment_succeeded are
handled. The session is retrieved from Stripe before confirming its test mode,
exact amount/currency, paid status and association with the known order/quote.
Events are deduplicated in a transaction. Unpaid completed sessions wait for
confirmation. Late payments against changed requests require scope review.
Neither a signed test payment nor a browser return releases a report.

Live payment endpoints remain blocked. No real Stripe account, sandbox session,
payment, webhook registration, bank connection or deployment has been created.
Provider API calls are mocked in tests; the real SDK verifies synthetic webhook
signatures. Account connection and an actual provider sandbox round trip remain
necessary before describing the Stripe integration as externally verified.

41 Python unittest cases pass across the four test suites. Browser checks pass
for page-only mode and the actual Flask-backed saved-draft/quote flow, including
refresh, corrections, original history, new-topic handling, mobile layout and
rejection of a fake payment-success return URL. Fixtures use synthetic requests
and temporary local files. Screenshots contain synthetic report requests.

To run the saved-draft preview locally, use `python preview_server.py`; it binds
only to 127.0.0.1:5071. Sandbox checkout is off unless JS_ENABLE_SANDBOX_CHECKOUT
is 1 and STRIPE_TEST_KEY plus STRIPE_TEST_WEBHOOK_SECRET are securely configured
in the local environment. Prefer a restricted test key with only the needed
permissions. Use a local Stripe CLI webhook forwarder for sandbox events; the
loopback-only webhook is intentionally not a public provider endpoint. Do not
paste secrets in this chat or commit them. The static preview requires no keys.

## Before taking the first payment

Move the local store to durable production storage, complete customer access,
test the provider sandbox round trip and review the live checkout integration.
A browser redirect is not payment confirmation.
Prepare the seller disclosures, privacy information, cancellation instructions,
and the explicit early-start request needed if beginning a consumer service
during the cancellation period. Review the complete report and order process
before deployment. Payment does not release an unreviewed report.

`CUSTOMER_TERMS_DRAFT.md` prepares those customer-facing decisions for review;
it proposes a 14-day clarification window after delivery, with service errors
always corrected free. It is not an active contract or finished privacy notice.

The free and report pages now link to each other with a clear Preview label.
The seller page reads configuration rather than hardcoding personal details.
The local preview loads the ignored seller-private.json file; deployment would
use seller environment variables. Public review copies of this worksheet and
the draft terms redact the owner's personal details. Runtime escaping and the
unconfigured seller case are covered by tests.

Keep income/expense records from the first transaction. Determine HMRC Self
Assessment registration duties using the official guidance; this work has not
registered the owner with HMRC. Incorporating later requires updating the seller,
contracts and payment account appropriately, not merely adding “Ltd” to the name.

## Official references

- https://www.gov.uk/become-sole-trader/register-sole-trader
- https://www.gov.uk/become-sole-trader/choose-your-business-name
- https://www.gov.uk/online-and-distance-selling-for-businesses
- https://support.stripe.com/questions/verify-your-bank-account-ownership?locale=en-GB
- https://support.stripe.com/questions/waiting-on-your-first-stripe-payout-what-you-need-to-know?locale=en-GB

`python sole_trader_launch.py` prints the outstanding launch work. It cannot
enable payments, register a business or deploy. Seller/offer fields can be
provided through the JS_SELLER_* and JS_REPORT_* environment variables listed
in the source; missing information is never inferred.
