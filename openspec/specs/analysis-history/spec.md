# Analysis History Specification

## Purpose

Keeps past analyses so that reliability can be compared over time, and removes them when they expire.

## Requirements

### Requirement: Analyses are archived

The system SHALL save every completed analysis and list the newest first.

#### Scenario: Runs in the same minute

- **WHEN** several analyses finish within one minute
- **THEN** they are still listed newest first

#### Scenario: Damaged record

- **WHEN** one saved record is unreadable
- **THEN** the others are still listed

### Requirement: Trends compare one source with itself

The system SHALL report whether reliability is improving, stable or degrading separately for each source.

#### Scenario: Different projects

- **WHEN** analyses of two projects exist
- **THEN** each project gets its own trend

#### Scenario: Figures are meaningless

- **WHEN** an analysis has fewer than 2 failures or no duration
- **THEN** it has no MTBF and is not part of a trend

### Requirement: Reports can be exported

The system SHALL provide a self-contained HTML report for each analysis, with the same figures as the trends.

#### Scenario: Report

- **WHEN** the report of an analysis is requested
- **THEN** its MTBF and failure rate equal those in the trends

#### Scenario: Attempt to read other files

- **WHEN** a report is requested with an identifier that points outside the archive
- **THEN** the request is refused

### Requirement: Old data expires

The system SHALL delete results older than the retention period, by default 90 days, at start-up and daily.

#### Scenario: Expired results

- **WHEN** a result is older than the retention period
- **THEN** it and everything stored with it is deleted

#### Scenario: Retention switched off

- **WHEN** the retention period is 0
- **THEN** nothing is deleted automatically

#### Scenario: Too short a period

- **WHEN** a manual clean-up asks for less than 7 days
- **THEN** it is refused

### Requirement: Trends compare like with like

A trend verdict SHALL only compare analyses whose duration was measured in the same way, in the order they were made.

#### Scenario: Runs measured differently

- **WHEN** earlier analyses measured the duration only up to the last failure
- **THEN** they are listed but do not affect the verdict

#### Scenario: Restored backup

- **WHEN** a backup was restored and file dates changed
- **THEN** the order of the analyses stays the same
