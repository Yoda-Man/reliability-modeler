# Agent Tools Specification

## Purpose

Gives AI agents the analyses, issues and stack traces through the Model Context Protocol.

## Requirements

### Requirement: Agents get analysis results

The agent server SHALL offer tools for the brief, issues, stack traces, trends and new analyses, and SHALL leave out images and raw network data.

#### Scenario: Run an analysis

- **WHEN** an agent starts an analysis
- **THEN** it receives the results without images

#### Scenario: Newest analysis by default

- **WHEN** an agent asks for a brief without naming an analysis
- **THEN** it gets the newest one

### Requirement: Failures are explained to the agent

The agent server SHALL pass on the reason when a request fails.

#### Scenario: Request refused

- **WHEN** the system refuses a request
- **THEN** the agent receives the system's explanation

#### Scenario: System not running

- **WHEN** the system cannot be reached
- **THEN** the agent is told that it is unreachable

### Requirement: Local credentials stay local

The agent server MUST NOT send the login of the local installation to another address.

#### Scenario: Another address configured

- **WHEN** the agent server is pointed at another installation
- **THEN** the local login is not sent to it
