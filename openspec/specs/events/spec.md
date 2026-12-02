# events Specification

## Purpose

Lets visitors discover the events RevEngAI organises or takes part in, see each event's dates, venue, fees and programme, and lets staff maintain events, venues and sessions.

## Requirements

### Requirement: Events list split into upcoming and past

The system SHALL show a public events page listing upcoming events (end date today or later) in ascending start-date order, and past events (end date before today) in descending start-date order. Each entry shows title, start date (plus end date for multi-day upcoming events) and location unless the event is online.

#### Scenario: Upcoming and past separation

- **WHEN** a visitor opens the events page
- **THEN** an event that ended yesterday appears under "Past Events"
- **AND** an event ending today appears under "Upcoming Events"

#### Scenario: No upcoming events

- **WHEN** no event ends today or later
- **THEN** the page shows "No upcoming events at the moment."

### Requirement: Event detail page

The system SHALL serve each event at a stable URL keyed by its public identifier, showing title, dates, location, summary, Markdown description, programme and venue details. An unknown identifier SHALL return 404. Location reads as the venue name and city, else the free-text external location, else "Online". The browser title SHALL read `<event title> — RevEngAI`.

#### Scenario: Unknown event

- **WHEN** a visitor requests an event URL with an identifier that does not exist
- **THEN** the system responds with 404

#### Scenario: Venue block

- **WHEN** the event has a venue
- **THEN** the page shows the venue name, address, postal code, city, country and its Markdown description

### Requirement: Programme of sessions

The system SHALL list an event's sessions in start-time order on the detail page, each with title, start–end time in Brussels local time and Markdown programme. Optional sessions are labelled "(optional)" and invitation-only sessions "(invitation only)"; invitation-only sessions are listed publicly but their invite code is never shown.

#### Scenario: Invitation-only session listed

- **WHEN** an event has an invitation-only session
- **THEN** the detail page shows the session with the "(invitation only)" label

### Requirement: Registration call-to-action on the event page

For events organised by RevEngAI, the detail page SHALL show a "Register" button while registration is open (see event-registration), with remaining spots when a participant limit is set, a waiting-list notice when the event is full, and the fee in effect today (early-bird when active, otherwise regular) with the student fee when non-zero and the currency when the event is not free. When registration is not open it SHALL show "Registration for this event is closed."

#### Scenario: Full event still accepts waitlist

- **WHEN** registration is open and all spots are taken
- **THEN** the page says the event is full and registering places the visitor on the waiting list

#### Scenario: Limited spots

- **WHEN** registration is open, the limit is 30 and 28 spots are held
- **THEN** the page shows "2 spots remaining."

#### Scenario: Early-bird fee

- **WHEN** early-bird prices apply today
- **THEN** the page shows the early-bird regular and student fees and the early-bird deadline

### Requirement: External events

An event with an external URL SHALL be treated as external: the detail page shows a "Visit event page" link to that URL and no registration block, and staff SHALL NOT be able to enable registration for it.

#### Scenario: Enabling registration on an external event

- **WHEN** staff save an event that has an external URL with registration enabled
- **THEN** the save is rejected with "External events cannot have registration open."

### Requirement: Next event on the homepage

The homepage SHALL feature the next event whose end date is today or later (earliest start date first) with title, dates, location, summary and a "Learn more" link; with no such event, no event card is shown.

#### Scenario: Ongoing event featured

- **WHEN** an event started yesterday and ends tomorrow, and another starts next week
- **THEN** the homepage features the ongoing event

### Requirement: Staff event administration

Staff SHALL manage events in the admin with type (kick-off, demonstration, workshop, meeting), title, summary (max 200 characters), description, dates, venue or external URL/location, registration toggle, deadline, participant limit (0 = unlimited) and fees (regular, student, currency, early-bird deadline and early-bird fees; non-negative integers). The end date SHALL not precede the start date.

#### Scenario: Event list in admin

- **WHEN** staff open the events changelist
- **THEN** each row shows whether registration is actually accepting submissions now, confirmed/total registrations (with the limit when set) and the location linked to its venue

#### Scenario: Upcoming and past tabs

- **WHEN** staff select the "Upcoming" or "Past" tab
- **THEN** events that have not ended (end date today or later) are listed under "Upcoming"
- **AND** events that ended before today are listed under "Past"

#### Scenario: Fees round-trip

- **WHEN** staff save an event with fees in a non-EUR currency
- **THEN** the currency is kept on subsequent saves

### Requirement: Staff session administration

Staff SHALL edit an event's sessions inline with title, start and end time, visibility (required / optional / private), Markdown programme and attached files. Each session gets an auto-generated, read-only 8-character uppercase alphanumeric invite code, shown to staff so they can share it. Session end SHALL be after its start and session dates SHALL fall within the event's dates.

#### Scenario: New private session

- **WHEN** staff add a private session
- **THEN** an 8-character invite code is generated and shown read-only

#### Scenario: Session outside event dates

- **WHEN** staff save a session outside the event's dates
- **THEN** the save is rejected
