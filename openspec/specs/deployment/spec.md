# deployment Specification

## Purpose
What the shipped configuration and images expose, require and state about themselves.

## Requirements

### Requirement: The shipped configuration is closed by default
The Compose file SHALL publish only the UI, and SHALL run both services without extra privileges.

#### Scenario: Published ports
- **WHEN** the Compose file is read
- **THEN** the UI is the only service with a published port

#### Scenario: Least privilege
- **WHEN** the Compose file and images are read
- **THEN** both services drop all capabilities, block privilege escalation and run as non-root users

#### Scenario: Secrets are required
- **WHEN** the API key or the login password is not set
- **THEN** the system refuses to start and names the missing setting

### Requirement: Images identify themselves
Both images SHALL carry their title, description, licence, source and documentation address.

#### Scenario: Image labels
- **WHEN** either image is inspected
- **THEN** all five labels are present

### Requirement: Releases have one version
Every place that states the current version SHALL state the same one.

#### Scenario: Version in all places
- **WHEN** a release is prepared
- **THEN** the engine, the UI package and all documents name the same version

### Requirement: `latest` always names one complete release
A release SHALL move the `latest` tag of either image only after both images of that release are published.

#### Scenario: Interrupted release
- **WHEN** publishing stops after the first image
- **THEN** `latest` still names the previous release for both images
