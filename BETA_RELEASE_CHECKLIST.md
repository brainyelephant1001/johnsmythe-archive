# John Smythe Research V3 — beta release gate

**Development only:** branch `feature/claim-intake-v1`; test service `john-smythe-investigation-test`. Do not change or redeploy the public V1 service or merge to `main` merely to run these checks.

## What the current beta actually does
- Accepts pasted claims and TXT/PDF/DOCX text; image uploads are preview-only.
- Searches external web sources through the configured search provider and reads selected supported articles.
- Breaks down statements and displays **related publisher extracts**, or explicitly says when no sufficiently related passage was found.
- Produces a short unverified result and a detailed research worksheet. Saves drafts locally to the tester's browser.
- Keeps all machine-produced truth findings at **❔ NOT VERIFIED / NOT ESTABLISHED**. Green-check and red-cross legends do not mean those verdicts are available.

## Already tested automatically
- GitHub feature and claims intake workflows green on commit `2c8e0cf451407ed1f3e76a55b12f92b9009d8632`.
- Four-statement BBC Riyadh airport case: related warnings and Saturday injuries; **no related source passage** for Sunday/Thursday distinction or the detailed nationality breakdown.
- 12 and 13 reported for the Saturday incident are flagged for review; 18 across several attacks must not be compared as if it were Saturday's count.
- New claims clear old search and report state; zero search results and failed reads never produce a positive or negative factual verdict.
- Uninspected original links are displayed separately in the worksheet and not treated as verified source evidence.
- Render deployment `dep-dbe2bpt9fdbs7393bucg` reported live.

## Remaining manual acceptance checks — not certified by CI
1. In a normal browser open https://john-smythe-investigation-test.onrender.com/investigate and refresh.
2. Paste the BBC Riyadh airport test claim and the original YouTube URL; press **Investigate automatically**.
3. Confirm that four statement checks appear; the last two must say **NO RELATED PASSAGE FOUND** with no misleading evidence link.
4. Confirm the quick result compares only 12 versus 13 same-event deaths, not the 18 multi-attack total.
5. Expand the worksheet. Confirm that the YouTube link is listed as user-submitted **not inspected or authenticated**, rather than as a checked publisher record.
6. Confirm no green/red factual verdict is issued, that each retrieved source link opens to its actual publisher, and that the full worksheet remains readable.
7. Test a second unrelated claim to ensure earlier results and search leads are cleared; then use Clear.
8. Test a failed/empty search and confirm the result explicitly remains unverified or incomplete.
9. Run once on the intended device/browser and note any errors and timeouts.

**If any step fails:** stop the external invitation, save the precise text/screenshot, fix on this branch, run both CI suites and only redeploy V3 after success.

## External introduction / claims policy
Present this as an **early research-assistance beta**, not a fully autonomous fact-checking authority. Three press sources repeating an event are not necessarily independent corroboration or primary evidence. Ask invitees to inspect original sources. Do not promise that all links, videos or images are automatically authenticated.

## Deployment controls
- V3 service: `srv-dbdrtjgn74is73emtv70`
- Workspace: `tea-db5oqtrbc2fs739kfq40`
- Auto-deploy disabled; use manual deployment after green CI only.
- Public V1 service `srv-db5p3jcs728c738iuerg` must remain unchanged.
