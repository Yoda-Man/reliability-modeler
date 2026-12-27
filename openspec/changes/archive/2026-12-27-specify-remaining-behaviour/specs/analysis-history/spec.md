## ADDED Requirements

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
