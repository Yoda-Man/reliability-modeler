# Spec Delta

## ADDED Requirements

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
