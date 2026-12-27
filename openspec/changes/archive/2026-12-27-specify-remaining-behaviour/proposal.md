# Proposal

## Why

The first specifications covered the main path. Reading the rest of the system against its documents showed behaviour nobody had written down, and defects no test could notice.

| Problem | Evidence |
|---|---|
| Runs that cannot be compared are called stable | the Trends page shows "MTBF Stable (0%)" when the runs were measured differently |
| The change in failure rate is wrong for reliable systems | MTBF from 2,000 h to 4,000 h is reported as a rate change of -20% instead of -50% |
| One damaged record stops whole pages | a record whose figures are text makes trends, the brief and the report fail with an internal error |
| Incomplete category rules vanish | `Database []` is accepted, then ignored, and its events become Uncategorized |
| The dashboard invents figures | categories without a centrality are drawn at 0.01, and rates for periods under one hour are too low |
| The newest failures are missing from the MTBF chart | the last window is never drawn |
| Text promises more than the figures show | co-occurrence is described as one failure triggering another, and the manual page says "Certification Ready V2.8.0" |

## What Changes

- Each defect above is fixed.
- Settings, backups, deployment, network queries and the documents themselves get specifications and tests.
- Documents are checked against the code by tests, so they cannot drift unnoticed.

## Capabilities

### New Capabilities

- `analysis-settings`: engine settings and how they are kept
- `data-protection`: backup and restore
- `deployment`: what the shipped configuration exposes and requires
- `documentation`: documents that match the system

### Modified Capabilities

- `analysis-history`, `failure-categorization`, `failure-network`, `issue-insights`, `dashboard`, `service-health`, `access-control`

## Impact

The API, the graph wording, the UI views, both scripts and all documents. Stored data is unchanged.
