# Spec Delta

## ADDED Requirements

### Requirement: Token stays with Sentry

The token MUST NOT be sent to a server that Sentry redirects to, unless it is the same server or another sentry.io server over a secure connection.

#### Scenario: Redirect to another server

- **WHEN** Sentry's answer redirects to a different server
- **THEN** the request stops with an explanation and the token is not sent there
