## ADDED Requirements

### Requirement: Incomplete rules are refused
The system SHALL refuse to save a rule without a category name or without keywords, naming its line.

#### Scenario: Rule without keywords
- **WHEN** the user saves `Database []` on line 2
- **THEN** the change is refused, the message names line 2, and the old rules stay in force

#### Scenario: Rule without a name
- **WHEN** the user saves `[timeout, refused]`
- **THEN** the change is refused and the message names the line
