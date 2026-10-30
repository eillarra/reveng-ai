# publications Specification

## Purpose

Shows the project's own publications alongside related external work, with links to the DOI or full text, and lets the team keep internal comments on each.

## Requirements

### Requirement: Publications page grouped by origin

The publications page SHALL list publications authored by the team under "RevEngAI Publications" and all others under "Related Publications", each ordered by year (newest first) then title, showing title, year, authors and venue. With none at all it shows "No publications listed yet."

#### Scenario: Own and external

- **WHEN** one own and one external publication exist
- **THEN** each appears under its own heading

### Requirement: Publication links

Each publication SHALL link to `https://doi.org/<doi>` labelled "DOI" when a DOI is set, otherwise to its full-text URL labelled "Full text", otherwise no link.

#### Scenario: DOI preferred

- **WHEN** a publication has both a DOI and a full-text URL
- **THEN** only the DOI link is shown

### Requirement: Staff management and team comments

Staff SHALL manage publications (title, comma-separated authors, own flag, year, venue, abstract, DOI, URL, attached files) in the admin and add team comments attributed to a team member. Comments are internal and never shown on the public site.

#### Scenario: Comment stays internal

- **WHEN** staff add a comment to a publication
- **THEN** the public publications page does not show it
