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

### Requirement: One bad record does not hide the others
The system SHALL keep history, trends, briefs and reports available when an archived record holds unusable values, and SHALL NOT present such values as figures.

#### Scenario: Unusable figures
- **WHEN** a record holds text, negative or infinite values where figures belong
- **THEN** history and trends still show the other runs, and the record's own brief and report open without its figures

#### Scenario: Markup in a record
- **WHEN** a record holds HTML in any field
- **THEN** the report shows it as text or leaves it out, and never as markup

### Requirement: Changes are computed exactly
The system SHALL compute changes between runs from unrounded figures.

#### Scenario: Very reliable system
- **WHEN** the time between failures doubles from 2,000 to 4,000 hours
- **THEN** the failure rate is reported as 50% lower

### Requirement: History is read in pages
The system SHALL return archived runs newest first, a page at a time.

#### Scenario: Second page
- **WHEN** 3 runs exist and a page of 2 starting after the second run is requested
- **THEN** the oldest run is returned with a total of 3

#### Scenario: Page no longer exists
- **WHEN** runs expire while the last page is open and the page is loaded again
- **THEN** the UI shows the last page that still has runs

### Requirement: Retention periods are sensible
The system SHALL accept retention periods of 7 to 36,500 days for manual removal.

#### Scenario: Absurdly long period
- **WHEN** removal is requested for a period of a billion days
- **THEN** the request is refused with the allowed range and nothing is removed
