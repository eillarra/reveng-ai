# discoverability Specification

## Purpose

Makes the public site understandable to search engines and AI agents through structured data, Markdown versions of pages, an `llms.txt` index and sitemaps.

## Requirements

### Requirement: Structured data for site and events

Public pages SHALL embed schema.org JSON-LD. The homepage describes the website and the organisation; the events page is a collection page with breadcrumb and an item list of upcoming and past events; an event page describes the event with a stable identifier, breadcrumb, dates, location, description (summary, else first 200 characters of the description), price offer when not free, and its non-private sessions as parts. Workshops are typed as education events.

Currently violated: baseline B37.

#### Scenario: Private sessions omitted

- **WHEN** an event has one required and one private session
- **THEN** its structured data lists only the required session as a part

#### Scenario: Paid event

- **WHEN** the regular fee is 50 EUR
- **THEN** the structured data includes an offer with price 50 and currency EUR

### Requirement: Structured data for blog and publications

The blog list and each blog post, and the publications page, SHALL embed schema.org JSON-LD describing the posts (with a stable id-based identifier) and publications, with breadcrumbs.

Currently violated: baseline B17.

#### Scenario: Blog post page

- **WHEN** a visitor opens a published blog post
- **THEN** the page embeds structured data describing that post

### Requirement: Markdown for agents

Public pages SHALL return a Markdown version with YAML front matter (including `kind` and `description` where known) when the request's Accept header asks for `text/markdown`, and SHALL vary on Accept. In debug mode a `for_agents=1` query parameter forces Markdown. Pages without a dedicated Markdown version are converted from their HTML.

Currently violated: baseline B17.

#### Scenario: Agent requests event

- **WHEN** a client requests an event page with `Accept: text/markdown`
- **THEN** the response is Markdown starting with front matter `kind: "event"` and the event title as heading

#### Scenario: Browser request

- **WHEN** a browser requests the homepage without asking for Markdown
- **THEN** regular HTML is returned

### Requirement: llms.txt index

The system SHALL serve `/llms.txt` as plain text listing the site's public, agent-ready pages — homepage, events list, blog list and publications list — grouped by kind, and SHALL exclude private-area pages, pages addressed by an identifier (event pages, registration pages) and utility pages such as the registration-deleted page.

#### Scenario: Private area excluded

- **WHEN** a client fetches `/llms.txt`
- **THEN** it does not contain the private area URL

### Requirement: Sitemaps and crawler rules

The system SHALL serve a sitemap index at `/sitemap.xml` with sections for static pages and events (every event, weekly change frequency, last modified from its last update), and SHALL serve crawler rules at `/robots.txt` disallowing the admin and account areas and pointing to the sitemap.

Currently violated: baseline B18, B36.

#### Scenario: Event in sitemap

- **WHEN** an event is created
- **THEN** its URL appears in the events sitemap section
