# Design

## Context

Archived records are plain files that people can restore, copy or edit, so their contents cannot be trusted. Documents repeat facts that live in code: versions, variables, routes and tools.

## Goals / Non-Goals

**Goals:** every page keeps working when one record is bad; every figure shown is measured; documents match the code.

**Non-Goals:** repairing damaged records, user accounts, new features.

## Decisions

- **Clean a record once, where it is read, instead of in each view.** One place decides what a usable figure is, so all views agree.
- **Compute changes from unrounded figures.** Rounding is for display only.
- **Leave a category out of a chart when its position is unknown.** An invented position looks like a measurement.
- **Describe links as "occur together" and "followed by".** The data shows order and frequency, not cause.
- **Test documents by comparing them with the code,** not by keeping a second list that would need maintenance.
- **Test backup and restore with a stand-in for Docker.** Refusals and project names are checked on every run; a real round trip is done before a release.

## Risks / Trade-offs

- A taxonomy with an incomplete rule can no longer be saved -> the message names the line. Existing files keep loading.
