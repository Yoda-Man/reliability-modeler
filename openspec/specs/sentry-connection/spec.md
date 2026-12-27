# Sentry Connection Specification

## Purpose

Connects the system to a Sentry account safely, and finds the organizations and projects that account can read.

## Requirements

### Requirement: Token can be connected from the UI

The system SHALL accept a Sentry token entered in the UI, check it with Sentry before saving, and store it so that only the application can read it.

#### Scenario: Valid token is saved

- **WHEN** a user submits a token that Sentry accepts
- **THEN** the token is saved and used for later analyses
- **AND** the reply says how many organizations it can see

#### Scenario: Rejected token is not saved

- **WHEN** Sentry rejects the submitted token
- **THEN** nothing is saved and the reason is returned

#### Scenario: Organization token is explained

- **WHEN** a user submits a Sentry organization token, which cannot read events
- **THEN** it is refused with the kind of token to create instead

#### Scenario: Token can be removed

- **WHEN** a user removes the saved token
- **THEN** it is deleted from storage

### Requirement: Token is never disclosed

The system MUST NOT return the token in any response.

#### Scenario: Status hides the token

- **WHEN** the connection status is requested
- **THEN** only whether a token is set, its source and its type are returned

### Requirement: Server-set token takes precedence

A token set in the server environment SHALL be used instead of one saved in the UI, and MUST NOT be changeable from the UI.

#### Scenario: Environment token wins

- **WHEN** a token is set in the server environment and a user submits another
- **THEN** the submission is refused and the environment token stays in use

### Requirement: Organizations in every region are found

The system SHALL list every organization the token can see and SHALL use each organization's own Sentry region.

#### Scenario: Organization in another region

- **WHEN** an organization is hosted outside the default Sentry region
- **THEN** its projects and events are read from its own region

#### Scenario: Untrusted region address

- **WHEN** Sentry reports a region address that is not a secure sentry.io address
- **THEN** that address is ignored and never receives the token

#### Scenario: Self-hosted Sentry

- **WHEN** a self-hosted Sentry address is configured
- **THEN** all requests go to that address

### Requirement: Token stays with Sentry

The token MUST NOT be sent to a server that Sentry redirects to, unless it is the same server or another sentry.io server over a secure connection.

#### Scenario: Redirect to another server

- **WHEN** Sentry's answer redirects to a different server
- **THEN** the request stops with an explanation and the token is not sent there
