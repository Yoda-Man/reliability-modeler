# Access Control Specification

## Purpose

Keeps the system closed to anyone without credentials, and limits what a single client can consume.

## Requirements

### Requirement: API requires a key

Every API route except the health checks SHALL require the API key, and the API MUST NOT start without one.

#### Scenario: Missing or wrong key

- **WHEN** a request has no key or a wrong one
- **THEN** it is refused

#### Scenario: No key configured

- **WHEN** the API starts without a key
- **THEN** it stops with an explanation

### Requirement: UI requires a login

Every page of the UI except its health check SHALL require the configured user name and password.

#### Scenario: Wrong password

- **WHEN** a user signs in with a wrong password
- **THEN** access is refused and the browser asks again

#### Scenario: No password configured

- **WHEN** the UI runs without a password
- **THEN** it refuses every request instead of opening up

### Requirement: Requests are limited

The API SHALL limit the request rate and the size of request bodies.

#### Scenario: Too many requests

- **WHEN** a client exceeds the request limit
- **THEN** it is told to retry later

#### Scenario: Oversized body

- **WHEN** a request body exceeds the size limit, whether or not its size was declared
- **THEN** it is refused

#### Scenario: Forged client address

- **WHEN** a client sends its own forwarding address and no trusted proxy is configured
- **THEN** that address is ignored

### Requirement: Other websites cannot act for the user

The UI SHALL refuse requests that change data or start work when a browser sends them from another website.

#### Scenario: Request from another website

- **WHEN** a page on another website submits a request using the user's saved login
- **THEN** it is refused and does not reach the API

#### Scenario: Request from the UI or a script

- **WHEN** the request comes from the UI itself or from a non-browser client
- **THEN** it is accepted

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
