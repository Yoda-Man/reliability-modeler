# Spec Delta

## ADDED Requirements

### Requirement: Trends compare like with like

A trend verdict SHALL only compare analyses whose duration was measured in the same way, in the order they were made.

#### Scenario: Runs measured differently

- **WHEN** earlier analyses measured the duration only up to the last failure
- **THEN** they are listed but do not affect the verdict

#### Scenario: Restored backup

- **WHEN** a backup was restored and file dates changed
- **THEN** the order of the analyses stays the same
