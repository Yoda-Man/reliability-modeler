## ADDED Requirements

### Requirement: Figures are never invented
The dashboard SHALL show a figure only when it can be computed from the data.

#### Scenario: Centrality unknown
- **WHEN** a category has no centrality in the network
- **THEN** it is left out of the risk landscape

#### Scenario: Short period
- **WHEN** 10 failures occurred in half an hour
- **THEN** the failure rate is 20 per hour

#### Scenario: Single failure
- **WHEN** an analysis holds one failure
- **THEN** the time between failures is shown as not available

#### Scenario: Newest failures in the chart
- **WHEN** the time between failures is charted
- **THEN** the last point covers the newest failures

### Requirement: Runs that cannot be compared are not judged
The Trends page SHALL NOT give a verdict or a percentage when a source has no comparable runs.

#### Scenario: No comparable runs
- **WHEN** a source has two runs that were measured differently
- **THEN** the page says they cannot be compared and shows both runs

### Requirement: Controls have names
Every input and icon button SHALL have a name that assistive technology can read.

#### Scenario: Settings controls
- **WHEN** a screen reader reaches the category rules, solver, tolerance and multi-label controls
- **THEN** each announces its name, and the switch announces whether it is on

#### Scenario: Archive controls
- **WHEN** a screen reader reaches the search field and the page buttons of the archive
- **THEN** each announces its name

### Requirement: Damaged history entries can be displayed
The archive page SHALL display entries with missing fields.

#### Scenario: Entry without details
- **WHEN** an entry has no source and no figures
- **THEN** the page lists it with "n/a" and the other entries stay usable

### Requirement: Old messages disappear
The Sentry page SHALL clear a listing error once a later listing succeeds.

#### Scenario: Listing works again
- **WHEN** projects of one organization fail to load and those of another then load
- **THEN** the error is no longer shown
