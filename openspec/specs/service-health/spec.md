# Service Health Specification

## Purpose

Lets operators see whether the system works, find the cause of a problem, and recover its data.

## Requirements

### Requirement: Health reflects reality

The health check SHALL report whether results can be stored, rules can be read and Sentry is connected.

#### Scenario: Not connected to Sentry

- **WHEN** no Sentry token is set
- **THEN** health is degraded but the service stays available

#### Scenario: Storage not writable

- **WHEN** results cannot be stored
- **THEN** health reports an error

### Requirement: Requests can be traced

Every response SHALL carry a request identifier that also appears in the logs.

#### Scenario: Unexpected error

- **WHEN** an unexpected error occurs
- **THEN** the user sees the request identifier and no internal details

### Requirement: Errors have one format

Every API error SHALL be returned as an object with a readable detail message.

#### Scenario: Invalid input

- **WHEN** a request contains invalid input
- **THEN** the detail names the field and the problem

### Requirement: Metrics are published

The API SHALL publish request, analysis and ingestion counters for monitoring.

#### Scenario: Metrics

- **WHEN** the metrics are requested
- **THEN** they are returned in Prometheus format

### Requirement: UI and API share one identifier

The UI SHALL pass a request's identifier to the API unchanged.

#### Scenario: Client-supplied identifier

- **WHEN** a client sends its own valid identifier
- **THEN** the UI and the API log the same identifier
