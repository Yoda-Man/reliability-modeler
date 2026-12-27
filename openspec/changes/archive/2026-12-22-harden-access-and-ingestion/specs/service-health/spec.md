# Spec Delta

## ADDED Requirements

### Requirement: UI and API share one identifier

The UI SHALL pass a request's identifier to the API unchanged.

#### Scenario: Client-supplied identifier

- **WHEN** a client sends its own valid identifier
- **THEN** the UI and the API log the same identifier
