# Failure Ingestion Specification

## Purpose

Reads failure events from Sentry for one project or a whole organization, reliably and without silently losing data.

## Requirements

### Requirement: Events are read for the chosen period

The system SHALL read all events of the chosen project for the last 1 to 90 days, up to a limit of 5,000 events per project.

#### Scenario: Events span several pages

- **WHEN** a project's events do not fit in one Sentry page
- **THEN** all pages are read in order

#### Scenario: Event limit reached

- **WHEN** a project has more events than the limit
- **THEN** the newest events are analysed
- **AND** the result is marked as truncated

#### Scenario: Invalid request

- **WHEN** the organization, project, period or forecast length is missing or out of range
- **THEN** the request is refused with an explanation before Sentry is contacted

#### Scenario: No events

- **WHEN** the project has no events in the period
- **THEN** the user is told that no failure events were found

### Requirement: Temporary Sentry failures are retried

The system SHALL retry when Sentry is rate limiting, failing or unreachable, and SHALL report the problem when retries run out.

#### Scenario: Rate limited

- **WHEN** Sentry answers that the rate limit is exceeded and says how long to wait
- **THEN** the request is repeated after that time

#### Scenario: Sentry stays unavailable

- **WHEN** Sentry keeps failing after 3 retries
- **THEN** the analysis stops with an error that names the cause

### Requirement: Whole organizations can be analysed

The system SHALL combine up to 50 projects of an organization into one timeline and SHALL report how many failures each contributed.

#### Scenario: All projects are combined

- **WHEN** a user analyses all projects
- **THEN** the timeline holds the events of every project, with a count per project

#### Scenario: One project is truncated

- **WHEN** one project reaches the event limit
- **THEN** every project is trimmed to the same start, so the merged timeline is not skewed

### Requirement: Long reads are abandoned cleanly

The system SHALL stop reading from Sentry when the request times out.

#### Scenario: Request times out while reading

- **WHEN** reading takes longer than the allowed time
- **THEN** the user gets a timeout message and reading stops

### Requirement: Interrupted responses are retried

The system SHALL treat a response that stops part-way as a temporary failure.

#### Scenario: Connection drops during a response

- **WHEN** the connection is lost while a response is being read
- **THEN** the request is repeated, and reported as a network error if it keeps failing

### Requirement: Missing projects are reported

When projects are left out of an organization-wide analysis, the system SHALL name them and the reason.

#### Scenario: Some projects cannot be read

- **WHEN** Sentry refuses one project and allows the others
- **THEN** the analysis completes with a warning that names the project and the reason

#### Scenario: Too many projects

- **WHEN** the organization has more projects than the limit
- **THEN** the projects left out are named in the warning

#### Scenario: No project can be read

- **WHEN** Sentry refuses every project
- **THEN** the reason is returned instead of saying that there are no failures

### Requirement: Fully ignored data is explained

When Ignore rules match every event, the system SHALL say so.

#### Scenario: Everything is ignored

- **WHEN** all events match Ignore rules
- **THEN** the user is told how many events were ignored
