# site-content Specification

## Purpose

Lets staff change site copy and transactional email wording from the admin without a deployment.

## Requirements

### Requirement: Editable page copy

Staff SHALL edit page copy as unique dotted keys (max 64 characters) with text values. Keys starting with `reveng_ai.` are available on every page (project name, summary, description, alternate name); page-specific keys (`homepage.`, `registration.`) are available on their pages. Pages SHALL fall back to built-in default wording when a key is missing.

#### Scenario: Homepage copy

- **WHEN** staff set `homepage.intro`
- **THEN** the homepage renders it as Markdown below the project description

#### Scenario: Missing registration copy

- **WHEN** `registration.closed_title` is not set
- **THEN** the closed page shows "Registration is closed"

### Requirement: Project identity from content

The homepage title (browser title) SHALL use `reveng_ai.alternateName`, falling back to "RevEngAI", and the footer SHALL show `reveng_ai.name`, falling back to "Reverse Engineering in the age of AI".

#### Scenario: No alternate name

- **WHEN** `reveng_ai.alternateName` is not set
- **THEN** the homepage title is "RevEngAI"

### Requirement: Editable transactional emails

Each transactional email (registration confirmation, registration expired, waitlist promotion, documents available) SHALL be a staff-editable template identified by a code, with a subject and a Markdown body that may use template variables and filters. Emails are sent with a plain-text part (the rendered Markdown) and an HTML part (Markdown converted to HTML), from "RevEngAI <no-reply@ugent.be>".

#### Scenario: Variables rendered

- **WHEN** the confirmation body contains `{{ registration.name }}`
- **THEN** the sent email contains the registrant's name

### Requirement: Template safety

The system SHALL reject saving an email template whose subject or body uses the `load`, `include`, `extends` or `debug` template tags, with "Template tags 'load', 'include', 'extends', and 'debug' are not allowed." Templates SHALL receive primitive context values only; model methods SHALL not be callable from an email template.

#### Scenario: Forbidden tag

- **WHEN** staff save a body containing `{% include "x.html" %}`
- **THEN** the save is rejected on the body field
