# Spec Delta

## ADDED Requirements

### Requirement: Issue figures cover the analysed period

Issue counts and shares SHALL only include events that are part of the analysed timeline.

#### Scenario: Trimmed timeline

- **WHEN** the timeline was trimmed to a common start
- **THEN** older events are not counted and the shares do not exceed 100% in total
