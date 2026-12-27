## ADDED Requirements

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
