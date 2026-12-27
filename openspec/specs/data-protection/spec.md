# data-protection Specification

## Purpose
Backup and restore of a deployment's results, settings and failure categories, without losing data when something goes wrong.

## Requirements

### Requirement: Backups cover the right deployment
Backup and restore SHALL act on the same Compose project as the running system, including a project name set in `.env`.

#### Scenario: Project name in the environment file
- **WHEN** `.env` sets a Compose project name and a backup is made
- **THEN** that project's volumes are backed up

#### Scenario: Deployment not found
- **WHEN** the volumes do not exist
- **THEN** the backup fails and names the missing volume

### Requirement: Restores are safe
Restore SHALL change nothing unless the archive is complete and the system is stopped.

#### Scenario: System is running
- **WHEN** a restore starts while a container uses the volumes
- **THEN** it is refused and nothing is changed

#### Scenario: Damaged archive
- **WHEN** the archive is truncated
- **THEN** it is refused and nothing is changed
