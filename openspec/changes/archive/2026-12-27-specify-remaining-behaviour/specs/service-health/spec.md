## ADDED Requirements

### Requirement: Invalid configuration stops the start
The API SHALL refuse to start with a setting that is not a valid number, naming the setting.

#### Scenario: Number expected
- **WHEN** the retention period is set to "ninety"
- **THEN** the API does not start and the message names the setting

### Requirement: Metrics stay bounded
The system SHALL publish a fixed set of metric series whatever clients send.

#### Scenario: Invented request methods
- **WHEN** a client sends requests with made-up methods
- **THEN** they are counted together under one label

### Requirement: Logs are machine-readable
The API SHALL write one JSON object per line with time, level, source, message and request identifier.

#### Scenario: Message with line breaks
- **WHEN** a logged message contains quotes and line breaks
- **THEN** the entry is still one valid JSON line

### Requirement: The status badge tells states apart
The UI SHALL distinguish working, degraded, failing and unreachable.

#### Scenario: Badge states
- **WHEN** the API reports ok, degraded or error, or does not answer
- **THEN** the badge shows a different state for each
