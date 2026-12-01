# Baseline — 2026-10-30 (refreshed 2026-12-01)

Sources: branch `fix/spec-bugs` (`fix/file-events-hardening` → `fix/sentry-sdk-3` → `main`@6f8f35c)

## Summary

- 10 capabilities, 57 requirements: 1 complete, 9 partial, none broken.
- 25 open findings: 4 bug, 13 gap, 2 drift, 5 question, 1 dead. Cleanup pass: dead admin export routes removed (3186187) and B33's migration drift fixed (0009, 29426eb). Fixed findings — B3, B6, B7, B8, B10, B27, B28, B29, B31, B35, B36, B37 — are collapsed to one line with their fixing SHA (branch SHAs until merge).
- Findings are ordered by priority: **P1** access, exposure and XSS; **P2** correctness and data integrity; **P3** gaps and operational work; **P4** product questions and dead code.
- B1 is now proven end to end: POST `/u/signup/` with a participant's email creates an account whose `User.email` is set, signs it in with an unverified address, and the private session file of that participant's confirmed registration is served.
- Admin output is the second exposure: three `mark_safe` calls interpolate staff-entered event titles and venue names, so a staff user with event permissions can run script in a superuser's admin session (B35).
- Deletion does not clean up session files: `Event` and `Session` have no `GenericRelation`, so deleting either leaves the `File` rows and their S3 objects behind; a public orphan stays downloadable at `/files/` (B34).
- Discoverability now points at the site: migration 0011 seeds the `django_site` row from `SITE_URL`, so `/llms.txt` and the sitemap use the real host (B36), and workshop detail graphs keep `EducationEvent` instead of being overwritten by `to_stub()` (B37). Markdown representations for blog and publications remain under B17.
- Deployment: `manage.py check --deploy` reports W008 (no `SECURE_SSL_REDIRECT`), W021 (no HSTS preload) and two W036 warnings because MySQL drops allauth's conditional unique constraints. W008/W021 depend on the proxy/HSTS plan and the dropped constraints do not change the B1 path, so none is a finding.
- CI runs pytest only — no ruff and no migration drift check — although AGENTS.md says CI enforces ruff; recorded under B33.
- Page cache: responses are keyed by full URI. `success` and `calendar` are cached for 30 s under their UUID, `manage` is not cached (the CSRF token opens a session), and private pages plus event detail are `never_cache`; no new leak.
- **Fix first (P1):** B1 (close self sign-up or require verified email), B4 (shorten the browser cache lifetime for public files), B34 (delete files session/event), B2 (confirm `UGENT_TENANT_ID`). **Next (P2):** B12, B13, B5 + B11, B9, B14.

## Map

| Capability         | Scope                                                                                                                                  | Backend anchors                                                                                                                                                                                    | Client anchors                                                    |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| events             | Event list/detail, programme, venue, fees, external events, homepage card; staff event/session admin                                   | reveng_ai/models/events.py, site/views/events.py, site/views/homepage.py, site/admin/events.py                                                                                                     | templates/events/, templates/homepage.html                        |
| event-registration | Register, duplicates/resend, capacity + waitlist, manage link confirm, 24 h expiry, manage/cancel, .ics, staff lists/exports/dashboard | models/event_registrations.py, site/forms.py, site/views/registration.py, tasks/registrations.py, services/email.py, services/reports/, site/admin/event_registrations.py, site/admin/dashboard.py | templates/registration/, templates/admin/index.html               |
| event-documents    | Session files via participant link, per-file tokens, documents-available email, private-area event folders                             | site/views/events.py, site/views/files.py, site/views/private.py, services/email.py, site/admin/events.py                                                                                          | templates/events/detail.html, templates/private/event*.html       |
| file-access        | Public / group / participant / support-group access, /files/ proxy, cache headers, S3 cleanup                                          | models/rel/files.py, site/views/files.py, services/s3.py                                                                                                                                           | all file links                                                    |
| shared-documents   | Private area landing, nested group folders, breadcrumbs                                                                                | models/documents.py, site/views/private.py, site/admin/documents.py                                                                                                                                | templates/private/index.html, templates/private/folder.html       |
| blog               | Published posts, PK→slug redirect, videos, public attachments                                                                          | models/contents.py, models/media.py, models/rel/videos.py, site/views/posts.py, site/admin/contents.py                                                                                             | templates/posts/                                                  |
| publications       | Own vs related publications, DOI/full-text links, team comments                                                                        | models/publications.py, models/rel/comments.py, site/views/publications.py, site/admin/publications.py                                                                                             | templates/publications/list.html                                  |
| site-content       | Editable page copy keys, transactional email templates                                                                                 | models/contents.py, models/emails.py, site/views/base.py, migrations/0003_email_templates.py                                                                                                       | templates/base.html                                               |
| discoverability    | JSON-LD, Markdown for agents, llms.txt, sitemaps, robots                                                                               | site/schemas/, site/sitemaps/, urls.py                                                                                                                                                             | site/www/robots.txt, *.md templates                               |
| platform           | UGent sign-in/out, admin access, site-wide cache                                                                                       | settings/base.py, settings/production.py, ugent_provider/                                                                                                                                          | templates/account/, templates/socialaccount/, templates/base.html |

## Capabilities

| Capability         | Reqs | Completeness | Tests  | Findings                                                                                                                        |
| ------------------ | ---- | ------------ | ------ | ------------------------------------------------------------------------------------------------------------------------------- |
| events             | 8    | partial      | tested | B15 (gap), B24 (gap), B35 (bug)                                                                                                 |
| event-registration | 13   | partial      | tested | B5 (bug), B9 (bug), B11 (gap), B12 (gap), B13 (gap), B14 (gap), B20 (question), B21 (question), B24 (gap), B30 (gap), B35 (bug) |
| event-documents    | 5    | partial      | tested | B1 (bug), B2 (question), B12 (gap), B16 (gap), B26 (gap), B34 (gap)                                                             |
| file-access        | 6    | partial      | tested | B1 (bug), B2 (question), B4 (bug), B23 (dead), B26 (gap), B34 (gap)                                                             |
| shared-documents   | 5    | partial      | tested | B22 (question), B32 (gap)                                                                                                       |
| blog               | 4    | partial      | thin   | B17 (drift), B23 (dead)                                                                                                         |
| publications       | 3    | partial      | thin   | B17 (drift), B19 (gap)                                                                                                          |
| site-content       | 4    | partial      | tested | B12 (gap), B25 (question)                                                                                                       |
| discoverability    | 5    | partial      | thin   | B17 (drift), B18 (gap)                                                                                                          |
| platform           | 4    | complete     | thin   | B1 (bug), B2 (question), B33 (drift, cross-cutting)                                                                             |

## Findings — P1: access, exposure and XSS

### B1 · bug · platform, file-access, event-documents · open

Self-service email/password sign-up is open, and email verification is "optional" (allauth default), so new accounts are signed in right away. The sign-in page only offers UGent. Private session files are granted to any signed-in user whose account email matches a confirmed registration. So anyone can sign up at `/u/signup/` with a participant's email address and download that participant's private session files.

- Sign-up open: `ACCOUNT_SIGNUP_FIELDS` with passwords, default adapter (`is_open_for_signup` → True), allauth 65.20.1 `EMAIL_VERIFICATION` = optional.
- Email-match grant does not check that the email is verified.
- Proven: the sign-up sets `User.email` (not just the unverified `EmailAddress` row), which is exactly the field `is_accessible_by_user` trusts.
  Evidence: bjorn-reveng-ai:reveng_ai/settings/base.py:111-112, bjorn-reveng-ai:reveng_ai/urls.py:15, bjorn-reveng-ai:reveng_ai/models/rel/files.py:119-121, bjorn-reveng-ai:reveng_ai/models/events.py:425-446, bjorn-reveng-ai:reveng_ai/site/templates/account/login.html:8-10
  Settle: proven — in the test client, POST to `/u/signup/` with `victim@example.com` returns 302, creates a user with that email and an unverified `EmailAddress`, signs it in, and `GET /files/<private session file>` passes the access check (200; S3 mocked, anonymous request 403). Close sign-up (adapter `is_open_for_signup=False`) or require a verified email for the participant grant.

### B35 · bug · platform, events, event-registration · fixed @dee6f98

Admin links escape staff-entered event and venue text with `format_html`.

### B29 · bug · discoverability · fixed @3f853c7

The JSON-LD filter escapes `<`, `>` and `&` before marking the graph safe.

### B3 · bug · blog · fixed @ba9bad9

Post pages filter linked videos on `video__is_public` and label unlabelled attachments with the filename.

### B4 · bug · file-access · open

Public files are still sent with a 1-year cache lifetime, so after staff make a file private, browsers keep serving the cached copy for up to a year. The site page cache no longer stores file bodies: S3 responses are streamed and public files are marked `private`, so the middleware skips them.

- Browser copy survives a public→private flip.
  Evidence: bjorn-reveng-ai:reveng_ai/site/views/files.py:156-160, bjorn-reveng-ai:reveng_ai/site/views/files.py:131-142
  Settle: shorten the public max-age (or version file URLs) so a public→private flip takes effect.

### B34 · gap · file-access, event-documents · open

File cleanup runs only from the row-deletion signal, and two paths bypass it.

- Replacing a file's upload in an inline keeps the row but stores the new object under a new key; the previous object is orphaned in the bucket with nothing pointing at it.
- Deleting an event or a session does not delete its `File` rows at all: `Event` and `Session` have no `FilesMixin`, so no `GenericRelation` cascades and the `post_delete` signal never fires. The row's `content_object` becomes `None`, a public orphan stays downloadable at `/files/<path>`, and the S3 object stays in the bucket.
- No command sweeps orphans (`clearcache` only clears the cache).
  Evidence: bjorn-reveng-ai:reveng_ai/models/rel/files.py:71, bjorn-reveng-ai:reveng_ai/models/rel/files.py:185-195, bjorn-reveng-ai:reveng_ai/services/s3.py:51-59, bjorn-reveng-ai:reveng_ai/models/events.py:90, bjorn-reveng-ai:reveng_ai/models/events.py:359, bjorn-reveng-ai:reveng_ai/models/contents.py:45, bjorn-reveng-ai:reveng_ai/models/documents.py:10
  Settle: proven — upload a file, replace the upload in the same inline row, save, then list the bucket: both objects remain. Separately, deleting an event with a session file leaves the `File` row (`File.objects.get(pk=…).content_object is None`) while deleting a post removes its file row; add `FilesMixin` to `Session` (the event cascade then reaches it) or an explicit `post_delete`, delete the old object on replacement, and add an orphan sweep.

### B2 · question · platform, file-access, event-documents · open

The UGent provider's tenant defaults to `organizations` when `UGENT_TENANT_ID` is unset, so any Microsoft work or school account can complete the social sign-in. The provider never marks the email as verified (`MicrosoftGraphProvider` sets no `email_verified`, and no `VERIFIED_EMAIL` is configured), so `EMAIL_AUTHENTICATION=True` does not auto-connect an existing account. The risk is elsewhere: the social sign-up copies the unverified `mail` / `userPrincipalName` claim into `User.email`, and the participant file grant trusts that field. If the env var is missing in production, a tenant that can set a user's `mail` claim to a participant's address can sign in and read that participant's private session files.
Evidence: bjorn-reveng-ai:reveng_ai/settings/base.py:114-120, bjorn-reveng-ai:reveng_ai/models/rel/files.py:119-121, bjorn-reveng-ai:reveng_ai/models/events.py:425-446
Settle: Confirm `UGENT_TENANT_ID` is set to the UGent tenant in production; if it is, make the setting required instead of defaulting. Also make the grant trust only a verified address: configure `VERIFIED_EMAIL` for the UGent domain (or require a verified `EmailAddress`) so the social claim is checked rather than copied into `User.email` (B1).

## Findings — P2: correctness and data integrity

### B12 · gap · event-registration, event-documents, site-content · open

Emails are sent synchronously in the request, with no failure handling, and nothing validates the rendered result before it is used.

- Registration: the registration is saved, then the confirmation email is sent. An SMTP error returns 500 even though the registration exists. A retry hits the duplicate-email error.
- Documents notification: now queued as a single Huey batch; per-recipient failures are isolated and logged (9b66709).
- A registrant name containing a line break makes the mail library raise `ValueError` before sending, so the request 500s after the registration was saved (confirmed).
- Admin validation accepts a template body that is not valid Django syntax (`{% if %}`); rendering raises `TemplateSyntaxError`, so the next registration 500s (confirmed).
  Evidence: bjorn-reveng-ai:reveng_ai/site/views/registration.py:72-85, bjorn-reveng-ai:reveng_ai/site/admin/events.py:303-310, bjorn-reveng-ai:reveng_ai/services/email.py:24-30, bjorn-reveng-ai:reveng_ai/models/emails.py:39-49, bjorn-reveng-ai:reveng_ai/models/emails.py:61
  Settle: Simulate an SMTP failure, then submit a name with a newline and save a broken template. Queue the emails through huey, validate the templates on save, and isolate per-recipient failures.

### B6 · bug · event-documents · fixed @b808509

Migration 0010 seeds the `registration.documents_available` template idempotently.

### B13 · gap · event-registration · open

The calendar download mishandles three edge cases.

- It contains only the registrant's sessions. For an event without sessions, "Add to calendar" downloads an empty calendar.
- A legacy registration with no event (the model documents the nullable FK for pre-Event rows) 500s the view at `registration.event.location_display`; the manage page guards the same field, the calendar does not.
- Every download mints a fresh UID per event, so re-importing the same .ics duplicates the entries instead of updating them.
  Evidence: bjorn-reveng-ai:reveng_ai/site/views/registration.py:198-230, bjorn-reveng-ai:reveng_ai/site/views/registration.py:209-223, bjorn-reveng-ai:reveng_ai/models/event_registrations.py:31-47, bjorn-reveng-ai:reveng_ai/site/templates/registration/manage.html:7-14
  Settle: proven — register for a session-less event and open the .ics (200, no `VEVENT`); a `Registration` with `event=None` raises `AttributeError` on the calendar URL (500); two downloads of the same registration return different `UID`s. Fall back to the event dates, guard the null event, and pass a stable `uid` (e.g. `<event uuid>-<session pk>`).

### B5 · bug · event-registration · open

When a waitlisted registrant is promoted to a spot, nobody tells them. The manage page promises "We will notify you if a spot becomes available."
Evidence: bjorn-reveng-ai:reveng_ai/models/events.py:302-319, bjorn-reveng-ai:reveng_ai/site/templates/registration/manage.html:16-19
Settle: Cancel a spot holder while someone is waitlisted and check the outbox. Send the promotion email from `promote_from_waitlist` (or from the deletion path) so the manage page's promise holds.

### B11 · gap · event-registration · open

Waitlisted registrants are only promoted when a spot holder is deleted. If staff raise `max_participants`, nobody is promoted, and the waitlist stays put until someone cancels.

- Nothing on the event save path calls promotion; there is no signal or admin hook.
- Staff cannot fix a stalled waitlist by hand either: `has_spot` is read-only in the registration admin, and there is no promote action.
  Evidence: bjorn-reveng-ai:reveng_ai/models/events.py:302-319, bjorn-reveng-ai:reveng_ai/models/event_registrations.py:84-91, bjorn-reveng-ai:reveng_ai/site/admin/event_registrations.py:66, bjorn-reveng-ai:reveng_ai/site/admin/event_registrations.py:69
  Settle: Raise the limit on a full event with a waitlist and check `has_spot`. Call promotion when `max_participants` grows and add an admin promote action.

### B9 · bug · event-registration · open

The capacity check runs at save time with no lock or transaction (`is_full` count, then insert). Two registrations submitted together for the last spot can both get a spot and exceed `max_participants`. Promotion has the same read-then-write pattern.
Evidence: bjorn-reveng-ai:reveng_ai/models/event_registrations.py:80-82, bjorn-reveng-ai:reveng_ai/models/events.py:310-317
Settle: Run concurrent submissions against a 1-spot event, or accept the risk given expected traffic.

### B14 · gap · event-registration · open

The registration admin declares `sessions` in `Meta.fields` but leaves it out of the fieldsets, so staff can neither see nor change which sessions a registrant attends. The only way to see them is the Excel export.

- Because `event` is editable while `sessions` is not revalidated, moving a registration to another event leaves the old event's sessions attached — wrong session columns in the reports, and for a signed-in user with that email, continued access to the old event's session files.
- A moved registration also keeps its spot: `has_spot` is only computed when the row is created, so moving it to a full event overbooks that event.
  Evidence: bjorn-reveng-ai:reveng_ai/site/admin/event_registrations.py:33, bjorn-reveng-ai:reveng_ai/site/admin/event_registrations.py:67-72, bjorn-reveng-ai:reveng_ai/models/event_registrations.py:48-53, bjorn-reveng-ai:reveng_ai/models/event_registrations.py:74-82, bjorn-reveng-ai:reveng_ai/models/rel/files.py:119-121, bjorn-reveng-ai:reveng_ai/models/events.py:425-446
  Settle: Open a registration with sessions in admin (no `sessions` input is rendered); then change its event and re-open it. Add `sessions` to a fieldset and, on an event change, revalidate the sessions and recompute `has_spot`.

### B28 · bug · events, event-registration · fixed @ff29e46

All date comparisons use `timezone.localdate()`.

### B27 · bug · events, event-registration · fixed @ff29e46

Admin tabs, KPIs and dashboard table filter on `end_date`.

### B7 · bug · events, event-registration · fixed @32cc4a9

Session and registration times render through `timezone.localtime()`.

### B8 · bug · events · fixed @1940042

`fee_currency` is in the Fees fieldset.

### B36 · bug · discoverability · fixed @f539acb

Migration 0011 seeds the `django_site` row from `SITE_URL`.

### B31 · bug · events · fixed @b45d3f9

The event detail page titles itself with the event name.

### B15 · gap · events · open

Event validation only rejects registration on external events. End date before start date, session end before start, and sessions outside the event dates are all accepted.
Evidence: bjorn-reveng-ai:reveng_ai/models/events.py:159-163, bjorn-reveng-ai:reveng_ai/models/events.py:379-380
Settle: Save an event that ends before it starts. Validate the date order in `Event.clean()` and in `Session.clean()`.

### B32 · gap · shared-documents · open

`Folder.parent` has no cycle guard. Setting a folder's parent to itself or to one of its descendants is accepted; `Folder.__str__` then recurses. The private-area breadcrumb walk now stops on repeated ancestors, so the folder page returns, but admin pages rendering the folder can still recurse.

Evidence: bjorn-reveng-ai:reveng_ai/models/documents.py:24-31, bjorn-reveng-ai:reveng_ai/models/documents.py:46-49, bjorn-reveng-ai:reveng_ai/site/views/private.py:96-113
Settle: proven — `full_clean()` accepts a self-parent and `str()` raises `RecursionError`; the breadcrumb walk has a visited guard, but self/descendant parents should also be rejected in `clean()`.

### B10 · bug · event-registration · fixed @9f3434e

The success page states the registration is pending confirmation.

## Findings — P3: gaps and operational work

### B33 · drift · cross-cutting · open

CI does not run the checks AGENTS.md promises. The only workflow runs pytest with migrations disabled; it never runs `ruff` (AGENTS.md says CI enforces it) or `makemigrations --check` (AGENTS.md documents it before commit). The model/migration drift this allowed was fixed by 0009, but nothing prevents the next one from reaching `main`.

- Workflow: `uv run pytest` only, `DJANGO_ENV=test`, migrations disabled.
- AGENTS.md: ruff "clean before commit (CI enforces)" and the drift check documented.
  Evidence: bjorn-reveng-ai:.github/workflows/tests_py.yml:24-30, bjorn-reveng-ai:reveng_ai/settings/test.py:25-41, bjorn-reveng-ai:AGENTS.md:38, bjorn-reveng-ai:AGENTS.md:53
  Settle: Add `ruff format --check`, `ruff check` and `makemigrations --check` steps to the workflow; both checks pass locally today.

### B17 · drift · discoverability, blog, publications · open

The blog and publications pages are only partly wired into the agent layer, although the spec requires all three pieces.

- JSON-LD serializers for posts, post lists, publications and publication lists are wired into their views; remaining gaps are the missing `llms_kind` / `llms_description` metadata and Markdown representations.
- Neither page sets `llms_kind` / `llms_description`, so `/llms.txt` files them under a bare "general" heading with no description.
- Their Markdown representation is missing: there is no `.md` template for them and the optional `markdownify` dependency is not installed, so `Accept: text/markdown` returns 501 for the blog list, a post page and the publications page.
  Evidence: bjorn-reveng-ai:reveng_ai/site/schemas/contents.py:13, bjorn-reveng-ai:reveng_ai/site/schemas/contents.py:70, bjorn-reveng-ai:reveng_ai/site/schemas/publications.py:13, bjorn-reveng-ai:reveng_ai/site/schemas/publications.py:68, bjorn-reveng-ai:reveng_ai/site/views/posts.py:12-16, bjorn-reveng-ai:reveng_ai/site/views/publications.py:10-14, bjorn-reveng-ai:reveng_ai/site/templates/base.html:9-13, bjorn-reveng-ai:pyproject.toml:7-23
  Settle: proven — `Accept: text/markdown` returns 200 for the homepage and event pages, 501 for `/blog/`, `/blog/<pk>/<slug>/` and `/publications/`; `/llms.txt` lists both under `## general` with no description. Add the markdown extra (or `.md` templates) and set the `llms` metadata.

### B37 · bug · discoverability, events · fixed @a7cbd2f

Workshop detail graphs keep `EducationEvent`.

### B26 · gap · event-documents, file-access · open

Staff cannot mark a session file public or restrict it to groups: the session file inline exposes only file and label, and there is no standalone file admin. Every session file is therefore private with no groups — visible only to participants and the support group — although the event page, the private area and the specs all support public and group-restricted session files (tests create those directly in the database).
Evidence: bjorn-reveng-ai:reveng_ai/site/admin/events.py:39-43, bjorn-reveng-ai:reveng_ai/site/admin/inlines.py:9-15, bjorn-reveng-ai:reveng_ai/models/rel/files.py:75-81, bjorn-reveng-ai:tests/test_events.py:587-603
Settle: Open an event's session file tab and look for the visibility controls; if absent, add `is_public` / `allowed_groups` to the inline or register a file admin.

### B18 · gap · discoverability · open

`robots.txt` exists in the repo, but no route or static root serves it. Its content is also stale: it disallows paths this site doesn't have (`/sc/`, `/sympa/`, `/images/`, `/files/private/`) and points the sitemap at `www.reveng-ai.be`, while production defaults to `reveng-ai.ugent.be`.
Evidence: bjorn-reveng-ai:reveng_ai/site/www/robots.txt:5-12, bjorn-reveng-ai:reveng_ai/urls.py:11-16, bjorn-reveng-ai:reveng_ai/settings/base.py:150-159
Settle: Request `/robots.txt` in production. Route it and rewrite the rules and sitemap URL for this site.

### B30 · gap · event-registration · open

The Excel reports mishandle two edge cases.

- An event with registrations but no sessions produces a Sessions report (and a sheet in the Full report) containing one empty worksheet named "Sheet": the export guard only checks registrations, and `build_workbook` never creates or reports a sheet-less workbook.
- Long session titles are cut to Excel's 31-character limit, which drops the local time range the spec requires. Two titles sharing that 31-character prefix collide; openpyxl appends " 1", producing a 32-character title and warning that some applications may not be able to read the file.
  Evidence: bjorn-reveng-ai:reveng_ai/services/excel.py:39-45, bjorn-reveng-ai:reveng_ai/services/excel.py:75-95, bjorn-reveng-ai:reveng_ai/services/reports/events.py:139-142, bjorn-reveng-ai:reveng_ai/services/reports/events.py:144-150, bjorn-reveng-ai:reveng_ai/site/admin/events.py:258-262
  Settle: proven — the sessions export for a registration-only event yields `["Sheet"]`; two long-titled sessions yield `['A very long session title that ', 'A very long session title that 1']` plus an openpyxl warning. Show "No sessions to export" and build unique names (e.g. title prefix + time + index).

### B24 · gap · events, event-registration · open

Fee configuration is only partly honoured. Early-bird deadline and prices can be set in the event admin and round-trip through the JSON payload, but nothing reads them: the event page, the registration page and the structured data always show or quote the regular and student fees. `is_free` also looks only at the regular fee, so an event with a free regular fee and a paid student fee renders as free and quotes no offer.

- Early-bird values: written by the admin form, read by nothing else (only the admin form and one round-trip test mention them).
- `is_free` ignores the student fee.
  Evidence: bjorn-reveng-ai:reveng_ai/models/events.py:33-45, bjorn-reveng-ai:reveng_ai/models/events.py:197-203, bjorn-reveng-ai:reveng_ai/site/admin/events.py:64-71, bjorn-reveng-ai:reveng_ai/site/admin/events.py:181-186, bjorn-reveng-ai:reveng_ai/site/templates/events/detail.html:59-63, bjorn-reveng-ai:tests/test_events.py:407-416
  Settle: Set an early-bird price with a deadline in the past and see whether any page mentions it. Read the early-bird values in the page/schema and include the student fee in `is_free`.

### B16 · gap · event-documents · open

Participant event links in the documents email expire after 7 days. An expired link is silently ignored: the event page just shows no private files, with no hint to open the manage page for a fresh link.
Evidence: bjorn-reveng-ai:reveng_ai/site/views/events.py:109-117, bjorn-reveng-ai:reveng_ai/services/email.py:110-122
Settle: Open a link older than 7 days. Show a "this link has expired, open your manage page" message instead of an empty programme.

### B19 · gap · publications · open

Team comments on publications are documented as "visible only in the Hub", but no Hub exists. Comments can only be read and written in the admin, and only for publications — the inline is not wired into posts or folders.

Evidence: bjorn-reveng-ai:reveng_ai/models/publications.py:18-20, bjorn-reveng-ai:reveng_ai/models/rel/comments.py:12-18, bjorn-reveng-ai:reveng_ai/site/admin/contents.py:29, bjorn-reveng-ai:reveng_ai/site/admin/publications.py:16
Settle: Product decision: build a Hub view in the private area, or treat admin-only comments as the intended state.

## Findings — P4: questions and dead code

### B20 · question · event-registration · open

Opening the manage link with GET confirms the registration. Mail security scanners (e.g. Microsoft Safe Links at UGent) fetch links automatically, which confirms registrations nobody looked at and makes the 24 h expiry pointless for those addresses.
Evidence: bjorn-reveng-ai:reveng_ai/site/views/registration.py:138-143
Settle: Decide whether confirmation should take an explicit POST (button) on the manage page.

### B21 · question · event-registration · open

The manage page accepts edits (details, optional and private sessions) and cancellations at any time, including after registration closed and after the event ended.
Evidence: bjorn-reveng-ai:reveng_ai/site/views/registration.py:155-174
Settle: Decide whether changes should lock when registration closes or the event starts.

### B22 · question · shared-documents · open

Folder `is_public` is described as "visible without authentication", but the whole private area requires sign-in. A public folder is only "visible to every signed-in user", while its public files are reachable anonymously by direct URL.
Evidence: bjorn-reveng-ai:reveng_ai/models/documents.py:32-35, bjorn-reveng-ai:reveng_ai/site/views/private.py:49
Settle: Decide which meaning is intended and fix either the help text or the views.

### B25 · question · site-content · open

`EMAIL_SUBJECT_PREFIX = "[RevEngAI] "` is set in production, but transactional mail goes through `send_mail`, which never applies it — only `mail_admins` does. Confirmation, expiry and documents emails therefore arrive with the template subject unchanged.
Evidence: bjorn-reveng-ai:reveng_ai/settings/production.py:105-107, bjorn-reveng-ai:reveng_ai/services/email.py:24-30
Settle: Read a real confirmation email's subject. If the prefix was intended, prepend it in the email service; otherwise drop the setting.

### B23 · dead · file-access, blog · open

`File.file_type` (default / image / cover / document / PDF) is stored but exposed nowhere — no file inline or admin shows it — and nothing reads it. Post cover images described in the model docstring are not rendered.

Evidence: bjorn-reveng-ai:reveng_ai/models/rel/files.py:52-59, bjorn-reveng-ai:reveng_ai/models/rel/files.py:78, bjorn-reveng-ai:reveng_ai/site/admin/inlines.py:14, bjorn-reveng-ai:reveng_ai/models/contents.py:45-51
Settle: Wire up `file_type` if cover images are wanted, otherwise drop the field.

## Retired ids

—
