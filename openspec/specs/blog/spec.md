# blog Specification

## Purpose

Publishes project news as blog posts with optional linked videos and downloadable attachments.

## Requirements

### Requirement: Published posts list

The blog page SHALL list only published posts, newest publication date first, each with title, publication date when set and author (full name, else username). With none it shows "No posts published yet."

#### Scenario: Draft hidden

- **WHEN** a post is not marked published
- **THEN** it does not appear on the blog page

### Requirement: Post detail and canonical URL

Each published post SHALL be served at `/blog/<id>/<slug>/` with title, date, author and Markdown body; lookup is by id, so the slug part does not affect which post is shown. `/blog/<id>/` SHALL redirect permanently to the current canonical URL. Unpublished or unknown posts return 404 on both URLs. A missing slug is generated from the title on save.

#### Scenario: Short URL

- **WHEN** a visitor opens `/blog/12/`
- **THEN** they are permanently redirected to `/blog/12/<slug>/`

#### Scenario: Draft by URL

- **WHEN** a visitor opens the URL of an unpublished post
- **THEN** the system responds 404

### Requirement: Linked videos

A post SHALL list its linked videos in staff-set order as external links titled with the video title, showing only videos marked public.

Currently violated: baseline B3.

#### Scenario: Private video

- **WHEN** a post links a video not marked public
- **THEN** that video is not listed

### Requirement: Public attachments

A post SHALL list its public file attachments under "Attachments", labelled by their label or file name; private attachments are never listed.

Currently violated: baseline B3.

#### Scenario: Private attachment

- **WHEN** a post has one public and one private attachment
- **THEN** only the public one is listed
