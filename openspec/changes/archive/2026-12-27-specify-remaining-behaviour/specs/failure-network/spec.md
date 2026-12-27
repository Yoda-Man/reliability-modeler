## ADDED Requirements

### Requirement: Links are not presented as causes
The system SHALL describe links as categories that occur together or follow one another, and SHALL NOT claim that one causes another.

#### Scenario: Plain-language summary
- **WHEN** a summary of a network with a hub and a cascade is produced
- **THEN** it speaks of categories connected to others and followed by others, not of triggers, prevention or ripple effects

#### Scenario: Single category
- **WHEN** all failures fall in one category
- **THEN** no network is produced, because there is nothing to connect

### Requirement: Highlights agree everywhere
The system SHALL give every network view the same keystone and bridge marks.

#### Scenario: Network query with marks
- **WHEN** a client asks for a network with the marks of each category
- **THEN** the marks equal those in the ranked list of categories

### Requirement: Networks can be compared across analyses
The system SHALL rank categories by how many recent analyses marked them as keystone.

#### Scenario: Recurring keystone
- **WHEN** a category is keystone in two of two analyses
- **THEN** it is listed with a count of 2 of 2

#### Scenario: Damaged analysis
- **WHEN** the stored events of one analysis are damaged
- **THEN** that analysis is left out and the other analyses are still compared
