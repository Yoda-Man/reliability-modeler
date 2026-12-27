# Failure Categorization Specification

## Purpose

Sorts failure events into categories using keyword rules the team can edit, and leaves out known noise.

## Requirements

### Requirement: Rules assign categories

The system SHALL assign each event the first category whose keywords match its description or, with multi-label on, every matching category.

#### Scenario: First matching rule wins

- **WHEN** an event matches two rules and multi-label is off
- **THEN** it gets the category of the first rule

#### Scenario: Multi-label

- **WHEN** an event matches two rules and multi-label is on
- **THEN** it gets both categories

#### Scenario: No rule matches

- **WHEN** an event matches no rule
- **THEN** it is labelled "Uncategorized"

### Requirement: Ignore rules remove noise

Events matching a rule named Ignore SHALL be left out of every figure and SHALL be counted separately.

#### Scenario: Ignored events

- **WHEN** an event matches an Ignore rule and also another rule
- **THEN** it is left out of the timeline, models, network and issue ranking
- **AND** it is counted as ignored

### Requirement: Events without a message are described

When Sentry has no real message for an event, the system SHALL describe it by error type, function and file.

#### Scenario: Upstream returned a web page

- **WHEN** an event's error text is an HTML page instead of data
- **THEN** the description says that an upstream service returned an HTML error page

### Requirement: Rules are validated

The system SHALL check rules before saving them and MUST NOT analyse with missing or unreadable rules.

#### Scenario: Malformed rule

- **WHEN** a user saves a rule that is not of the form Category [keyword, keyword]
- **THEN** it is refused, naming the line, and the previous rules stay in place

#### Scenario: Rules are missing

- **WHEN** an analysis starts while no rules can be loaded
- **THEN** it stops with an error instead of labelling everything Uncategorized

#### Scenario: First start

- **WHEN** the system starts without saved rules
- **THEN** the default rules are installed

#### Scenario: Restart keeps edits

- **WHEN** the system restarts after rules were edited
- **THEN** the edited rules are kept

### Requirement: Short keywords match words

Keywords of up to 3 characters SHALL match only as a whole word, and keywords of 4 or 5 characters only at the start of a word.

#### Scenario: Keyword inside another word

- **WHEN** the keyword "io" is defined and an event says "Validation failed"
- **THEN** the event does not match it

#### Scenario: Keyword in a joined name

- **WHEN** the keyword "sql" is defined and an event says "SQLException"
- **THEN** the event matches it

### Requirement: Incomplete rules are refused
The system SHALL refuse to save a rule without a category name or without keywords, naming its line.

#### Scenario: Rule without keywords
- **WHEN** the user saves `Database []` on line 2
- **THEN** the change is refused, the message names line 2, and the old rules stay in force

#### Scenario: Rule without a name
- **WHEN** the user saves `[timeout, refused]`
- **THEN** the change is refused and the message names the line
