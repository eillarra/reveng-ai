# shared-documents Specification

## Purpose

Gives signed-in project members a private area to browse document folders shared with their groups, organised in nested folders.

## Requirements

### Requirement: Private area landing

The private area SHALL require sign-in (anonymous visitors are redirected to the sign-in page) and SHALL list, alphabetically, the top-level folders visible to the user plus the "Events" entry (see event-documents). It shows the signed-in email. Pages in the private area are never cached.

#### Scenario: Anonymous visitor

- **WHEN** an anonymous visitor opens the private area
- **THEN** they are redirected to sign in

#### Scenario: Only visible folders listed

- **WHEN** a user in group "Board" opens the private area and top-level folders exist for "Board" and "Partners"
- **THEN** only the "Board" folder and "Events" are listed

### Requirement: Folder visibility

A folder SHALL be visible to a signed-in user when it is marked public, or when the user belongs to one of the folder's allowed groups. A non-public folder with no allowed groups is visible to nobody. A folder's parent SHALL not be itself or one of its descendants. Opening a folder that is not visible SHALL respond 403; an unknown folder responds 404.

#### Scenario: Forbidden folder

- **WHEN** a user outside the folder's groups opens its URL
- **THEN** the system responds 403

#### Scenario: Parent cycle

- **WHEN** a folder is saved with itself or a descendant as parent
- **THEN** the save is rejected

### Requirement: Folder contents

A folder page SHALL show its description, visible subfolders, and the files the user may access (see file-access), subfolders first, each sorted by name, with modification time and size ("size unavailable" when the size cannot be read). Public files carry a "Public" badge. An empty view shows "No files or subfolders available in this folder."

#### Scenario: Mixed contents

- **WHEN** a folder holds one visible and one hidden subfolder and one accessible and one restricted file
- **THEN** only the visible subfolder and accessible file are listed

### Requirement: Breadcrumbs

A folder page SHALL show a breadcrumb trail from the private area through each visible ancestor folder to the current folder; ancestors the user cannot see are skipped.

#### Scenario: Nested folder

- **WHEN** a user opens "Partners / Ghent University"
- **THEN** the breadcrumb reads Private area / Documents / Partners / Ghent University

### Requirement: Staff folder management

Staff SHALL manage folders in the admin with name, parent, description, public flag and allowed groups, editing subfolders and files (file, label, public flag, allowed groups) inline.

#### Scenario: Add file to folder

- **WHEN** staff upload a file in a folder's file tab
- **THEN** it appears in the folder for users allowed to access it
