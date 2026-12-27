# Issue Insights Specification

## Purpose

Turns an analysis into a ranked list of bugs with the evidence needed to fix them, for people and AI agents.

## Requirements

### Requirement: Issues are ranked

The system SHALL rank Sentry issues by their number of events, with project, location, first and last occurrence and a link to Sentry.

#### Scenario: Ranking

- **WHEN** an analysis contains several issues
- **THEN** they are listed with the most frequent first

#### Scenario: Issue with variants

- **WHEN** the events of one issue have different titles
- **THEN** the most common title is shown

#### Scenario: Burst

- **WHEN** at least 80% of an issue's events, and at least 20, fall within 24 hours
- **THEN** the issue is flagged as a burst

### Requirement: Stack traces on demand

The system SHALL fetch the stack trace of an issue or category from Sentry when asked, with the application's own code first, and MUST NOT store it.

#### Scenario: Stack trace of an issue

- **WHEN** the context of an issue is requested
- **THEN** its latest event is returned with error type, release and code locations

#### Scenario: Some events are gone

- **WHEN** Sentry has deleted one of the sample events
- **THEN** the remaining events are returned together with the reason for the missing one

#### Scenario: Newest analysis

- **WHEN** the context of the "latest" analysis is requested
- **THEN** the newest analysis is used

### Requirement: Personal data is left out

Stack-trace context MUST NOT include local variables, request data, user details or page addresses.

#### Scenario: Event holds personal data

- **WHEN** a Sentry event contains variables, a request body, a user and a URL
- **THEN** none of them appear in the context

### Requirement: Analyses can be summarised in one call

The system SHALL provide a brief with the verdict, trend, top issues, warnings and next steps of an analysis.

#### Scenario: Brief

- **WHEN** the brief of an analysis is requested
- **THEN** it contains all of these in one response

#### Scenario: Tiny issues are not recommended

- **WHEN** an issue causes less than 1% of failures and larger ones exist
- **THEN** the next steps do not mention it

### Requirement: Unreliable figures come with a warning

The system SHALL warn when an analysis can mislead.

#### Scenario: Catch-all categories dominate

- **WHEN** at least half of all failures are in catch-all categories
- **THEN** a warning says so and names errors to write rules for

#### Scenario: One issue dominates

- **WHEN** one issue causes at least half of all failures
- **THEN** a warning says the forecast mostly reflects that issue

#### Scenario: Healthy analysis

- **WHEN** none of the warning conditions apply
- **THEN** there are no warnings

### Requirement: Issue figures cover the analysed period

Issue counts and shares SHALL only include events that are part of the analysed timeline.

#### Scenario: Trimmed timeline

- **WHEN** the timeline was trimmed to a common start
- **THEN** older events are not counted and the shares do not exceed 100% in total

### Requirement: Small shares are visible
The system SHALL show a share above zero but below 1% as "<1%".

#### Scenario: Rare issue
- **WHEN** an issue holds 3 of 1,000 failures
- **THEN** its share is shown as "<1%", not "0%"

### Requirement: Missing event data is explained
The system SHALL say why event details are unavailable and what to do.

#### Scenario: Unknown category
- **WHEN** details are requested for a category the analysis does not have
- **THEN** the answer lists the categories it has

#### Scenario: Analysis without event data
- **WHEN** issues are requested for an analysis made before issue data was kept
- **THEN** the answer says to run a new analysis
