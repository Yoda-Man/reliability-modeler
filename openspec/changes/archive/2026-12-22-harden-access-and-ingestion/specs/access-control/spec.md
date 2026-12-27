# Spec Delta

## ADDED Requirements

### Requirement: Other websites cannot act for the user

The UI SHALL refuse requests that change data or start work when a browser sends them from another website.

#### Scenario: Request from another website

- **WHEN** a page on another website submits a request using the user's saved login
- **THEN** it is refused and does not reach the API

#### Scenario: Request from the UI or a script

- **WHEN** the request comes from the UI itself or from a non-browser client
- **THEN** it is accepted
