# Spec Delta

## ADDED Requirements

### Requirement: Quiet time counts

The observation period SHALL run from the first failure until the data was read.

#### Scenario: Quiet since the last failure

- **WHEN** failures stopped some time before the analysis
- **THEN** the time without failures is part of the duration and raises the MTBF

### Requirement: Forecasts cover the chosen period

Each model SHALL state the number of failures it expects in the forecast period, starting at the moment of the analysis.

#### Scenario: Expected failures

- **WHEN** a model fits
- **THEN** it states the failures expected in the forecast period

#### Scenario: No finite total

- **WHEN** a model assumes that failures never stop
- **THEN** no total or remaining number is given

### Requirement: Growth is significant

The system SHALL report a model only when the decrease in the failure rate is significant at 95% confidence.

#### Scenario: Growth could be chance

- **WHEN** failures occur at random with a constant rate and happen to be slightly more frequent early on
- **THEN** no model is reported
