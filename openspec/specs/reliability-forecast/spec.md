# Reliability Forecast Specification

## Purpose

Fits reliability growth models to the failure history and forecasts future failures, refusing to guess when the data does not support it.

## Requirements

### Requirement: Two growth models are fitted

The system SHALL fit the Goel-Okumoto and Musa-Okumoto models by maximum likelihood and SHALL report an AIC for each.

#### Scenario: Known parameters are recovered

- **WHEN** a large history is generated from known model parameters
- **THEN** the fitted parameters are within 1% of them for every solver setting

#### Scenario: Best model

- **WHEN** both models fit
- **THEN** the one with the lower AIC is presented as the best

### Requirement: Impossible fits are refused

The system MUST NOT report a model when the history shows no reliability growth or is too small.

#### Scenario: Constant failure rate

- **WHEN** failures are evenly spread over the period
- **THEN** no model is reported

#### Scenario: Rising failure rate

- **WHEN** failures become more frequent
- **THEN** no model is reported

#### Scenario: Too few failures

- **WHEN** there are fewer than 3 failures
- **THEN** no model is reported

#### Scenario: No model fits

- **WHEN** neither model can be fitted
- **THEN** the analysis still completes and says that no forecast is available

### Requirement: Analyses are bounded in time

An analysis that exceeds the time limit SHALL be stopped and MUST NOT be saved.

#### Scenario: Analysis times out

- **WHEN** the analysis exceeds the time limit
- **THEN** the user gets a timeout message
- **AND** nothing is added to the history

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
