# Dashboard Specification

## Purpose

Presents an analysis in the browser so that a team can see its reliability, what to fix, and how far to trust the figures.

## Requirements

### Requirement: Results are explained honestly

The dashboard SHALL state when data is missing, partial or not available instead of showing a misleading value.

#### Scenario: No model on the dashboard

- **WHEN** no model could be fitted
- **THEN** the dashboard says so and still shows counts, issues and timing

#### Scenario: Charts show a sample

- **WHEN** only the most recent events were sent to the browser
- **THEN** each chart says how many events it covers

#### Scenario: Request fails

- **WHEN** a page cannot load its data
- **THEN** it shows the error, not an empty state

### Requirement: Organizations and projects can be picked

The Sentry page SHALL list the organizations and projects the token can read.

#### Scenario: Pick a project

- **WHEN** a user chooses an organization
- **THEN** its projects are offered

### Requirement: Failure network is interactive

The dashboard SHALL draw the failure network and show the details of a selected category.

#### Scenario: Select a category

- **WHEN** a user selects a category by mouse or keyboard
- **THEN** what it triggers and what triggers it is listed

### Requirement: System status is live

The UI SHALL show the actual health of the system.

#### Scenario: API unreachable

- **WHEN** the API does not answer
- **THEN** the status shows that it is unreachable

### Requirement: Forecast is shown for the chosen period

The dashboard SHALL show the failures expected in the forecast period and name that period.

#### Scenario: Expected failures are shown

- **WHEN** a model fits
- **THEN** the number and the length of the forecast period are shown
