# Design

## Context

The engine measured time from the first to the last failure. All other figures build on that duration.

## Goals / Non-Goals

**Goals:** every displayed figure means what its label says.

**Non-Goals:** new models, new dependencies, or recalculating archived analyses.

## Decisions

- **The period starts at the first failure, not at the start of the look-back window.** A project may be younger than the window, and Sentry does not tell us. Counting unknown time as failure-free would overstate reliability.
- **Expected failures instead of remaining failures.** Musa-Okumoto has no finite total, so a "remaining" number depends on an arbitrary horizon. The forecast period is chosen by the user and works for both models.
- **Two length limits for keywords instead of word matching for all.** `refused` must still match `ECONNREFUSED`, and `timeout` must match `DatabaseTimeout`. Only short keywords cause false matches.
- **Laplace trend test to decide whether growth is real.** It is the standard test for this question in reliability engineering and needs only the mean failure time.
- **Archive entries record how the duration was measured.** Old runs stay visible but are not compared with new ones, or every upgrade would look like an improvement.
- **Links are converted to distances (1 / strength)** before computing betweenness.

## Risks / Trade-offs

- Figures change after the upgrade → explained in the changelog, and trends start a new comparison.
- A category that relied on a short keyword inside a longer word no longer matches → add the longer word as a keyword.
