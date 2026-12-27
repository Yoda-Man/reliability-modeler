# documentation Specification

## Purpose
Documents and in-app text that match the running system.

## Requirements

### Requirement: Documents match the system
The documents SHALL describe the settings, routes, commands and agent tools that exist, with their real defaults.

#### Scenario: Settings
- **WHEN** a setting is passed to the containers
- **THEN** the README and the environment template list it with the default the containers use

#### Scenario: Routes
- **WHEN** the API offers a route
- **THEN** the README lists it, and the README lists no route that does not exist

#### Scenario: Agent tools
- **WHEN** the agent server offers a tool
- **THEN** the README, its own guide and the UI page list it, and list no others

#### Scenario: Commands
- **WHEN** a document tells the reader to run a make target
- **THEN** that target exists

#### Scenario: Links
- **WHEN** a document links to another file or section of the project
- **THEN** the file and the section exist

### Requirement: In-app text is truthful
The UI SHALL NOT claim certifications, versions or guarantees that the system does not have.

#### Scenario: Data shared with an agent
- **WHEN** the user reads the privacy page
- **THEN** it says that results go to an AI agent's provider if the user connects one
