# Spec Delta

## ADDED Requirements

### Requirement: Short keywords match words

Keywords of up to 3 characters SHALL match only as a whole word, and keywords of 4 or 5 characters only at the start of a word.

#### Scenario: Keyword inside another word

- **WHEN** the keyword "io" is defined and an event says "Validation failed"
- **THEN** the event does not match it

#### Scenario: Keyword in a joined name

- **WHEN** the keyword "sql" is defined and an event says "SQLException"
- **THEN** the event matches it
