# analysis-settings Specification

## Purpose
Engine settings: how they are checked, kept and applied to analyses.

## Requirements

### Requirement: Settings are kept
The system SHALL use saved engine settings for every later analysis, also after a restart.

#### Scenario: Setting saved
- **WHEN** the user turns on multi-label tagging and saves
- **THEN** the setting is returned from then on

#### Scenario: Analysis uses the settings
- **WHEN** an analysis runs after a solver was saved
- **THEN** that solver is used

### Requirement: Invalid settings are refused
The system SHALL refuse unknown solvers and tolerances out of range, and keep the old settings.

#### Scenario: Unknown solver
- **WHEN** the user saves a solver that does not exist
- **THEN** the change is refused

### Requirement: Damaged settings do not stop the system
The system SHALL fall back to the default settings when the saved ones cannot be read.

#### Scenario: Unreadable settings
- **WHEN** the settings file is damaged
- **THEN** analyses run with the defaults

### Requirement: Failed saves are reported
The system SHALL say when settings could not be written.

#### Scenario: Storage refuses the change
- **WHEN** the settings cannot be written
- **THEN** the user gets an error, not a confirmation
