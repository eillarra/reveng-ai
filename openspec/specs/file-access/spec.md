# file-access Specification

## Purpose

Decides who may download each uploaded file (public, group-restricted, session participants) and serves files through the site so that access is checked on every request.

## Requirements

### Requirement: Public files

A file marked public SHALL be downloadable by anyone, signed in or not.

#### Scenario: Anonymous download

- **WHEN** an anonymous visitor requests a public file
- **THEN** the file is served

### Requirement: Private files require sign-in

A private file SHALL never be served to an anonymous visitor; the request is refused with 403.

#### Scenario: Anonymous request for private file

- **WHEN** an anonymous visitor requests a private file
- **THEN** the system responds 403

### Requirement: Group-based access

For a signed-in user, a private file SHALL be accessible when the user belongs to one of the groups set on the file. When the file has no groups of its own, membership in one of the groups of its containing folder grants access. Files with no groups on either level, outside sessions, are accessible to nobody but through public visibility.

#### Scenario: File-level group overrides folder

- **WHEN** a file restricted to group "Partners" sits in a folder open to group "Board", and a "Board"-only member requests it
- **THEN** access is refused

#### Scenario: Folder group

- **WHEN** a file without groups sits in a folder open to group "Board" and a "Board" member requests it
- **THEN** the file is served

### Requirement: Session files for participants and support staff

A private file attached to an event session SHALL also be accessible to signed-in users whose verified account email matches (case-insensitive) a confirmed, spot-holding registration that includes the session, and to members of the "Project Support Group". These grants apply in addition to any file-level groups.

Currently violated: baseline B2.

#### Scenario: Registered participant signed in

- **WHEN** a signed-in user whose verified email matches a confirmed registration for session A requests a private file of session A
- **THEN** the file is served

#### Scenario: Support group

- **WHEN** a member of "Project Support Group" requests any private session file
- **THEN** the file is served

### Requirement: Download proxy

Files SHALL be served from the site under `/files/<path>`, streaming the stored object with its content type and an inline disposition. An unknown path returns 404 and a refused access returns 403. Public files are sent with a 1-hour cache lifetime restricted to private caches (`Cache-Control: private`), keeping the site page cache out; private files are sent with no-cache headers.

#### Scenario: Unknown path

- **WHEN** someone requests a `/files/` path that matches no file
- **THEN** the system responds 404

#### Scenario: Private file caching

- **WHEN** an authorised user downloads a private file
- **THEN** the response forbids caching

#### Scenario: Public file caching

- **WHEN** an anonymous visitor downloads a public file
- **THEN** the response allows private browser caching for one hour

### Requirement: Stored object removed with the file

When a file is deleted, replaced, or its owning event or session is deleted, the system SHALL delete the stored object as well; a failure to delete the stored object SHALL NOT block the deletion. A cleanup command SHALL remove dangling File rows and stored objects that no File row references.

#### Scenario: Delete file

- **WHEN** staff remove a file attachment
- **THEN** its stored object is deleted from storage

#### Scenario: Dangling file

- **WHEN** a file row has no owning object
- **THEN** the file is not served and the cleanup command removes the row
