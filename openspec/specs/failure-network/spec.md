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
