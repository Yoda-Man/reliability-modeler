# Failure Network Specification

## Purpose

Shows how kinds of failure relate: which occur together, which follow each other, and which matter most.

## Requirements

### Requirement: Categories are linked by co-occurrence

The system SHALL link categories that occur together, with a strength between 0 and 1.

#### Scenario: Link strength

- **WHEN** categories occur together
- **THEN** every link strength is between 0 and 1

#### Scenario: Too little data

- **WHEN** there are fewer than 5 failures or only one category
- **THEN** no network is reported

### Requirement: Cascades are detected

The system SHALL report sequences of categories that follow each other within a time window, and how often each recurs.

#### Scenario: Recurring sequence

- **WHEN** the same sequence of categories happens on several separate occasions
- **THEN** it is counted once per occasion

### Requirement: Network queries are bounded

The network query interface SHALL be read-only and SHALL refuse queries that are too deep, too large or ask for too much.

#### Scenario: Excessive query

- **WHEN** a query asks for more network computations than allowed, including through aliases
- **THEN** it is refused before any work is done

#### Scenario: Schema discovery

- **WHEN** a client asks the query interface to describe its own schema
- **THEN** it is refused

### Requirement: Only categories that stand out are highlighted

A category SHALL be a keystone only when it is in the top 20% and above average, and a bridge only when it connects other categories.

#### Scenario: Equal categories

- **WHEN** all categories are equally important
- **THEN** none is highlighted

#### Scenario: Hub category

- **WHEN** one category is strongly linked to two others that are weakly linked to each other
- **THEN** it is both a keystone and a bridge

### Requirement: Cascade confidence is a probability

The confidence of a cascade SHALL be the fraction of occurrences of the first category that are followed by the second.

#### Scenario: Always followed

- **WHEN** one category is followed by another every time
- **THEN** the confidence is 100%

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
