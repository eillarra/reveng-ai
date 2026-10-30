# platform Specification

## Purpose

Covers site-wide behaviour: how project members sign in with their UGent Microsoft account, how staff reach the admin, and how public pages are cached.

## Requirements

### Requirement: Sign in with UGent

Project members SHALL sign in with their UGent Microsoft account. The sign-in page offers only "Continue with UGent", followed by a site-styled confirmation step; after sign-in the user lands on the homepage, or on the protected page they were trying to reach. Account pages live under `/u/`.

Currently violated: baseline B1, B2.

#### Scenario: Protected page

- **WHEN** an anonymous visitor opens the private area
- **THEN** they are sent to the sign-in page and return to the private area after signing in

#### Scenario: Self-service sign-up

- **WHEN** a visitor tries to create an account with an email and password
- **THEN** no account is created

### Requirement: Sign out

Signed-in users SHALL be able to sign out from a site-styled sign-out page linked in the footer.

#### Scenario: Sign out link

- **WHEN** a signed-in user views any page
- **THEN** the footer shows "Private area" and "Sign out" links

### Requirement: Admin access

Only staff users SHALL see an "Admin area" link in the footer and use the admin. Staff manage users and groups there; group membership is what grants access to restricted folders and files (see file-access).

#### Scenario: Non-staff user

- **WHEN** a signed-in non-staff user views a page
- **THEN** no "Admin area" link is shown

### Requirement: Public page caching

Public pages SHALL be cached site-wide for 30 seconds in production. Pages whose content depends on who is viewing (private area, event pages with personal file links) and private file downloads SHALL never be served from cache.

#### Scenario: Event page with participant link

- **WHEN** a participant opens an event page through their personal link
- **THEN** the response is generated fresh and not cached for other visitors
