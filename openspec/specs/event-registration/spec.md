# event-registration Specification

## Purpose

Lets anyone sign up for an organised event without an account, confirm and manage their registration through a private link, join a waiting list when the event is full, and gives staff registration lists and Excel exports.

## Requirements

### Requirement: When registration is open

Registration SHALL be open only when staff have enabled it, the event is not external, the event's end date has not passed, and the optional registration deadline has not been reached. Otherwise both the form page and form submissions SHALL respond 410 Gone with a "Registration is closed" page linking to all events; an unknown event SHALL respond 404.

#### Scenario: Deadline passed

- **WHEN** a visitor opens the registration form after the event's registration deadline
- **THEN** the system responds 410 with the closed page

#### Scenario: Past event left enabled

- **WHEN** registration is still enabled but the event ended yesterday
- **THEN** the form responds 410

#### Scenario: Submission after closing

- **WHEN** a visitor submits the form after staff disabled registration
- **THEN** no registration is created and the system responds 410

### Requirement: Registration form

The system SHALL require name, email and affiliation (max 200 characters each), accept a diet choice (no preference / vegetarian / vegan, default no preference) and free-text other dietary needs, and store the email in lowercase. On success the registrant is redirected to a success page and a confirmation email is sent.

#### Scenario: Missing required fields

- **WHEN** the form is submitted without an affiliation
- **THEN** the form is shown again with errors and nothing is saved

### Requirement: Session choice at registration

Required sessions SHALL be assigned automatically and shown as checked, disabled boxes; optional sessions are offered as checkboxes labelled with title and Brussels local start–end time; each private session gets its own invite-code field and is added only when the code matches exactly.

#### Scenario: Optional and private sessions

- **WHEN** a visitor selects one optional session and enters the correct code for one private session and a wrong code for another
- **THEN** the registration holds all required sessions, the selected optional session and only the private session whose code matched

### Requirement: One registration per email per event

The system SHALL reject a second registration for the same event with the same email (case-insensitive) with "This email address is already registered for this event." and offer a link that re-sends the confirmation email for the existing registration. The resend link SHALL be valid for 1 hour; an invalid or expired link returns the visitor to the registration form. A repeated request within 5 minutes SHALL NOT send another email.

#### Scenario: Duplicate email

- **WHEN** a visitor registers with `Ana@Example.org` and `ana@example.org` is already registered for the event
- **THEN** the form shows the duplicate error and a "receive your confirmation email again" link

#### Scenario: Concurrent duplicate submission

- **WHEN** two identical submissions race and the second hits the uniqueness rule at save time
- **THEN** the confirmation for the existing registration is re-sent unless one was sent in the last 5 minutes, and the visitor is redirected to its success page

#### Scenario: Resend within the cooldown

- **WHEN** a visitor follows the resend link twice within 5 minutes
- **THEN** only the first request sends an email and the success page says a confirmation was sent recently

### Requirement: Participant limit and waiting list

When an event has a participant limit, a new registration SHALL get a spot while fewer registrations than the limit hold spots, and SHALL otherwise be placed on the waiting list. Unconfirmed registrations hold spots until they expire. Waitlisted registrants see "You are currently on the waiting list. We will notify you if a spot becomes available." on their manage page.

#### Scenario: Event full

- **WHEN** the limit is 20, 20 registrations hold spots and someone registers
- **THEN** the new registration is waitlisted

#### Scenario: Unlimited event

- **WHEN** the participant limit is 0
- **THEN** every registration gets a spot

### Requirement: Waiting-list promotion

When a registration holding a spot is deleted (by the registrant, by staff, or by expiry) or the event's participant limit is increased or removed, and the event is no longer full, the system SHALL give the spot to the earliest-created waitlisted registration and notify that registrant that they now have a spot. Deleting a waitlisted registration SHALL NOT promote anyone. Staff SHALL also be able to trigger promotion manually from the event admin.

#### Scenario: Spot freed

- **WHEN** a spot holder cancels and two people are waitlisted
- **THEN** the one who registered first gets the spot and is notified

#### Scenario: Capacity increased

- **WHEN** staff increase the participant limit on a full event with a waitlist
- **THEN** the earliest waitlisted registrants are promoted until the event is full

### Requirement: Confirmation through the manage link

Each registration SHALL have a private manage link, sent in the confirmation email. Opening the link SHALL mark the registration as confirmed. The confirmation and expiry emails are staff-editable templates (see site-content).

#### Scenario: First visit confirms

- **WHEN** a registrant opens their manage link for the first time
- **THEN** the registration becomes confirmed

### Requirement: Expiry of unconfirmed registrations

Every 2 hours, the system SHALL delete registrations still unconfirmed 24 hours after creation, emailing each registrant beforehand; the email says whether registration is still open and links to the registration form. A failed expiry email SHALL NOT stop the deletion.

#### Scenario: Unconfirmed after a day

- **WHEN** a registration is 25 hours old and unconfirmed
- **THEN** the next run emails the registrant and deletes the registration, promoting a waitlisted registrant if it held a spot

#### Scenario: Confirmed registration kept

- **WHEN** a registration is a week old and confirmed
- **THEN** it is not deleted

### Requirement: Managing and cancelling a registration

Through the manage link, the registrant SHALL be able to update name, email, affiliation, optional sessions, private sessions (by entering or clearing invite codes) and dietary needs, seeing "Your registration has been updated." on success, and to cancel after a browser confirmation, which permanently deletes the registration and shows a "deleted" page. The manage page links to the event programme and a calendar download.

#### Scenario: Leaving a private session

- **WHEN** a registrant clears the invite code of a private session they joined and saves
- **THEN** they are removed from that session

#### Scenario: Cancel

- **WHEN** a registrant confirms cancellation
- **THEN** the registration is deleted and the registrant sees the deleted page

### Requirement: Calendar download

The system SHALL offer an `.ics` download per registration containing one calendar entry per session the registrant holds, titled "<event>: <session>", with session times, the event location and the event summary (or first 200 characters of the description). When the event has no sessions, the file SHALL contain one entry for the event dates. A registration holding no sessions yields a file with no session entries. A registration without an event returns 404.

#### Scenario: Two sessions

- **WHEN** a registrant holding two sessions downloads the calendar file
- **THEN** the file contains two events

#### Scenario: No sessions

- **WHEN** the event has no sessions
- **THEN** the file contains one entry covering the event dates

### Requirement: Staff registration lists

Staff SHALL reach an event's registrations from a "Registrations" button on the event, filterable by confirmed / waitlisted status and searchable by name, email and affiliation, with All / Confirmed / Not confirmed tabs that keep the event filter. Staff SHALL be able to edit a registration's event and sessions; sessions are scoped to the selected event, required sessions are added, and capacity is recomputed when a registration moves events. Staff cannot bulk-delete registrations.

#### Scenario: Status tab keeps event

- **WHEN** staff viewing one event's registrations switch to the "Confirmed" tab
- **THEN** the list stays limited to that event

### Requirement: Admin dashboard

The admin home SHALL show counts of upcoming events, registrations pending confirmation for them and draft posts, plus up to 8 upcoming events with confirmed/total, pending and spots left. Upcoming means the event has not ended (end date today or later).

#### Scenario: Ongoing event on the dashboard

- **WHEN** an event started yesterday and ends tomorrow
- **THEN** it is counted and listed as upcoming

### Requirement: Staff Excel exports

Staff SHALL be able to download, per event, a registrations report (name, email, affiliation, status Confirmed / Waitlisted / Pending, dietary summary, registration time in Brussels local time, one Yes column per session), a sessions report (one sheet per session, named with its local start–end time) and a full report combining both; with no registrations, staff get "No registrations to export" instead of a file.

#### Scenario: Empty export

- **WHEN** staff export an event with no registrations
- **THEN** no file is produced and a warning is shown

#### Scenario: No sessions

- **WHEN** staff export the sessions report for an event with no sessions
- **THEN** no file is produced and a "No sessions to export" warning is shown
