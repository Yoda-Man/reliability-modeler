## ADDED Requirements

### Requirement: The UI forwards only what the API needs
The UI SHALL forward only reading and submitting requests with a declared size, and SHALL pass on only known headers.

#### Scenario: Unsupported method
- **WHEN** a client sends any method other than GET or POST
- **THEN** it is not forwarded

#### Scenario: Undeclared size
- **WHEN** a client submits data without declaring its size
- **THEN** it is refused with status 411

#### Scenario: Extra headers
- **WHEN** a request carries cookies or credentials
- **THEN** the API does not receive them

### Requirement: Only the start page check is public
The UI SHALL require the login for every page and route except its health check.

#### Scenario: Public route
- **WHEN** a visitor without a login opens the health check and any other route
- **THEN** only the health check answers
