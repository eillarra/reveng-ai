# event-documents Specification

## Purpose

Gets session materials (slides, papers) to the people entitled to them: participants via a personal link on the event page, signed-in team members via the private area, and lets staff announce that documents are available.

## Requirements

### Requirement: Session files on the event page

The event detail page SHALL list, under each session, the files attached to it that the viewer may access: public files for everyone, and private files when the signed-in user is allowed (see file-access). Public files carry a "Public" badge. Files the viewer may not access are not listed.

#### Scenario: Anonymous visitor

- **WHEN** an anonymous visitor opens an event whose session has one public and one private file
- **THEN** only the public file is listed

### Requirement: Participant access link

The system SHALL let a participant without an account see private files of the sessions they registered for by opening the event page through their personal participant link. The link is valid for 7 days from issue; a fresh one is issued every time the manage page is opened ("View programme"). It only grants access when the registration belongs to that event, is confirmed and holds a spot. An invalid or expired link SHALL behave like no link.

#### Scenario: Participant opens programme

- **WHEN** a confirmed participant holding a spot in session A opens "View programme" from their manage page
- **THEN** the event page lists session A's private files, but not private files of sessions they did not join

#### Scenario: Waitlisted registrant

- **WHEN** a waitlisted registrant opens the event page through their link
- **THEN** no private files are listed

### Requirement: Per-file participant download links

Private files shown through a participant link SHALL be downloadable via a per-file link that is valid for 7 days, bound to that file and that registration. The download is refused (403) when the link is invalid, expired, issued for another file, or the registration no longer is confirmed, holds a spot and includes the file's session; an unknown file returns 404. Public files download without a link.

#### Scenario: Link for another file

- **WHEN** a participant reuses a file link with a different file identifier
- **THEN** the download is refused with 403

#### Scenario: Not in the session

- **WHEN** a participant link is presented for a file of a session the participant did not join
- **THEN** the download is refused with 403

### Requirement: Documents-available notification

Staff SHALL be able to email every confirmed, spot-holding participant of an event that documents are available — from the event page (after a confirmation dialog stating it cannot be undone) or for several selected events from the events list. Each email contains the participant's event link (valid 7 days) and manage link. Emails are queued for background delivery; staff see how many participants were queued for notification, or "No confirmed participants to notify." when there are none.

#### Scenario: Only confirmed spot holders

- **WHEN** staff notify an event with one confirmed spot holder, one unconfirmed and one waitlisted registrant
- **THEN** exactly one email is queued

### Requirement: Event folders in the private area

Signed-in users SHALL see an "Events" entry in the private area listing every event, newest first, labelled with its start date as YYMMDD followed by the title. Each event page lists the session files the user may access, grouped by session in session order with name, modification time and size; sessions without accessible files are omitted, and "No event files are available for your account yet." is shown when nothing is accessible.

#### Scenario: Grouped by session

- **WHEN** a member of an allowed group opens an event with files in two sessions
- **THEN** the files appear under each session's title, sorted by name
