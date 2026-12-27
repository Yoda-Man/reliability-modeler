# Spec Delta

## ADDED Requirements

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
