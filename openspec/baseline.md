# Baseline — 2026-10-30 (refreshed 2026-12-02)

Sources: `main` plus the 2026-12-02 hardening pass in the working tree.

## Summary

- 10 capabilities, 57 requirements: 3 complete, 7 partial, none broken.
- 9 open findings: 0 bug, 2 gap, 1 drift, 5 question, 1 dead. The 2026-12-02 hardening pass fixed B11, B12, B13, B14, B15, B17, B18, B24, B26, B30, B32 and B34 in 14c173d. Earlier fixed findings — B1, B3, B4, B5, B6, B7, B8, B9, B10, B27, B28, B29, B31, B35, B36, B37 — remain collapsed to one line.
- Findings are ordered by priority: **P1** access, exposure and XSS; **P2** correctness and data integrity; **P3** gaps and operational work; **P4** product questions and dead code.
- B1 is now proven end to end: POST `/u/signup/` with a participant's email creates an account whose `User.email` is set, signs it in with an unverified address, and the private session file of that participant's confirmed registration is served.
- Admin output is the second exposure: three `mark_safe` calls interpolate staff-entered event titles and venue names, so a staff user with event permissions can run script in a superuser's admin session (B35).
- Deletion now cleans up session files: `Event` and `Session` carry `FilesMixin`, replaced uploads delete their previous object, and `cleanup_orphaned_files` sweeps leftovers (B34).
- Discoverability now points at the site: migration 0011 seeds the `django_site` row from `SITE_URL`, so `/llms.txt` and the sitemap use the real host (B36), and workshop detail graphs keep `EducationEvent` instead of being overwritten by `to_stub()` (B37). Blog/publication Markdown and llms metadata are present (B17).
- Deployment: `manage.py check --deploy` reports W008 (no `SECURE_SSL_REDIRECT`), W021 (no HSTS preload) and two W036 warnings because MySQL drops allauth's conditional unique constraints. W008/W021 depend on the proxy/HSTS plan and the dropped constraints do not change the B1 path, so none is a finding.
- CI runs pytest only — no ruff and no migration drift check — although AGENTS.md says CI enforces ruff; recorded under B33.
- Page cache: responses are keyed by full URI. `success` and `calendar` are cached for 30 s under their UUID, `manage` is not cached (the CSRF token opens a session), and private pages plus event detail are `never_cache`; no new leak.
- **Remaining findings:** B2 (tenant/verified claim), B16 (expired participant link), B19/B20/B21/B22/B25 (product decisions), B23 (dead code), B33 (CI checks).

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
| discoverability    | JSON-LD, Markdown for agents, llms.txt, sitemaps, robots                                                                               | site/schemas/, site/sitemaps/, site/views/robots.py, urls.py                                                                                                                                       | *.md templates                                                    |
| platform           | UGent sign-in/out, admin access, site-wide cache                                                                                       | settings/base.py, settings/production.py, ugent_provider/                                                                                                                                          | templates/account/, templates/socialaccount/, templates/base.html |

## Capabilities

| Capability         | Reqs | Completeness | Tests  | Findings                                  |
| ------------------ | ---- | ------------ | ------ | ----------------------------------------- |
| events             | 8    | complete     | tested | —                                         |
| event-registration | 13   | partial      | tested | B20 (question), B21 (question)            |
| event-documents    | 5    | partial      | tested | B2 (question), B16 (gap)                  |
| file-access        | 6    | partial      | tested | B2 (question), B23 (dead)                 |
| shared-documents   | 5    | partial      | tested | B22 (question)                            |
| blog               | 4    | partial      | tested | B23 (dead)                                |
| publications       | 3    | partial      | tested | B19 (gap)                                 |
| site-content       | 4    | partial      | tested | B25 (question)                            |
| discoverability    | 5    | complete     | tested | —                                         |
| platform           | 4    | complete     | thin   | B2 (question), B33 (drift, cross-cutting) |

## Findings — P1: access, exposure and XSS

### B1 · bug · platform, file-access, event-documents · fixed @cadabcf

Local signup is closed (UGent social signup only) and the participant file grant requires a verified email; migration 0013 verifies existing UGent addresses.

### B35 · bug · platform, events, event-registration · fixed @dee6f98

Admin links escape staff-entered event and venue text with `format_html`.

### B29 · bug · discoverability · fixed @3f853c7

The JSON-LD filter escapes `<`, `>` and `&` before marking the graph safe.

### B3 · bug · blog · fixed @ba9bad9

Post pages filter linked videos on `video__is_public` and label unlabelled attachments with the filename.

### B4 · bug · file-access · fixed @68084f0

Public files carry `Cache-Control: private, max-age=3600`, so a public→private flip takes effect within the hour.

### B34 · gap · file-access, event-documents · fixed @14c173d

Replaced uploads delete the previous object on commit, Event/Session deletion cascades File rows and stored objects, dangling rows are refused and swept, and `cleanup_orphaned_files` handles leftovers.

### B2 · question · platform, file-access, event-documents · open

The UGent provider's tenant defaults to `organizations` when `UGENT_TENANT_ID` is unset, so any Microsoft work or school account can complete the social sign-in. The provider never marks the email as verified (`MicrosoftGraphProvider` sets no `email_verified`, and no `VERIFIED_EMAIL` is configured), so `EMAIL_AUTHENTICATION=True` does not auto-connect an existing account. The risk is elsewhere: the social sign-up copies the unverified `mail` / `userPrincipalName` claim into `User.email`, and the participant file grant trusts that field. If the env var is missing in production, a tenant that can set a user's `mail` claim to a participant's address can sign in and read that participant's private session files.
Evidence: bjorn-reveng-ai:reveng_ai/settings/base.py:114-120, bjorn-reveng-ai:reveng_ai/models/rel/files.py:119-121, bjorn-reveng-ai:reveng_ai/models/events.py:425-446
Settle: Confirm `UGENT_TENANT_ID` is set to the UGent tenant in production; if it is, make the setting required instead of defaulting. Also make the grant trust only a verified address: configure `VERIFIED_EMAIL` for the UGent domain (or require a verified `EmailAddress`) so the social claim is checked rather than copied into `User.email` (B1).

## Findings — P2: correctness and data integrity

### B12 · gap · event-registration, event-documents, site-content · fixed @14c173d

Email templates reject forbidden tags and invalid syntax, cannot call model methods, and confirmation-send failures are logged and reported without failing the saved registration.

### B6 · bug · event-documents · fixed @b808509

Migration 0010 seeds the `registration.documents_available` template idempotently.

### B13 · gap · event-registration · fixed @14c173d

The calendar falls back to the event dates only when the event has no sessions, returns 404 for eventless registrations, and uses stable UIDs across downloads.

### B5 · bug · event-registration · fixed @0fda7a4

Promotion queues an email to the registrant with the manage link.

### B11 · gap · event-registration · fixed @14c173d

Increasing or removing the participant limit promotes waitlisted registrants from the admin save path, and a permission-checked dialog action promotes manually.

### B9 · bug · event-registration · fixed @4ef4922

Capacity and promotion re-read the event under `select_for_update()`.

### B14 · gap · event-registration · fixed @14c173d

Registration admin exposes sessions, scopes them to the selected event, revalidates sessions and capacity on event moves, adds required sessions, and promotes the old event waitlist.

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

### B15 · gap · events · fixed @14c173d

Event and session validation rejects reversed ranges and sessions outside the edited event's dates.

### B32 · gap · shared-documents · fixed @14c173d

`Folder.clean()` rejects self-parent and descendant-parent assignments before a cycle can be saved.

### B10 · bug · event-registration · fixed @9f3434e

The success page states the registration is pending confirmation.

## Findings — P3: gaps and operational work

### B33 · drift · cross-cutting · open

CI does not run the checks AGENTS.md promises. The only workflow runs pytest with migrations disabled; it never runs `ruff` (AGENTS.md says CI enforces it) or `makemigrations --check` (AGENTS.md documents it before commit). The model/migration drift this allowed was fixed by 0009, but nothing prevents the next one from reaching `main`.

- Workflow: `uv run pytest` only, `DJANGO_ENV=test`, migrations disabled.
- AGENTS.md: ruff "clean before commit (CI enforces)" and the drift check documented.
  Evidence: bjorn-reveng-ai:.github/workflows/tests_py.yml:24-30, bjorn-reveng-ai:reveng_ai/settings/test.py:25-41, bjorn-reveng-ai:AGENTS.md:38, bjorn-reveng-ai:AGENTS.md:53
  Settle: Add `ruff format --check`, `ruff check` and `makemigrations --check` steps to the workflow; both checks pass locally today.

### B17 · drift · discoverability, blog, publications · fixed @14c173d

Blog list/detail and publications pages have Markdown templates that preserve Markdown bodies, include empty states, and expose `llms.txt` kind/description metadata.

### B37 · bug · discoverability, events · fixed @a7cbd2f

Workshop detail graphs keep `EducationEvent`.

### B26 · gap · event-documents, file-access · fixed @14c173d

Session-file admin inlines expose the public flag and allowed groups alongside the file and label.

### B18 · gap · discoverability · fixed @14c173d

`/robots.txt` is served by a view with the current admin/account rules and sitemap URL.

### B30 · gap · event-registration · fixed @14c173d

The sessions export warns when there are no sessions, and case-insensitively unique sheet names keep the local time range within Excel's 31-character limit.

### B24 · gap · events, event-registration · fixed @14c173d

Early-bird and student fees are read by the event page and JSON-LD, and `is_free` considers both current fees.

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
