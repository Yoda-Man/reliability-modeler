# Proposal

## Why

Writing down what each figure should mean exposed several that are wrong while all 310 tests pass. People make release decisions from these numbers.

| Problem | Evidence |
|---|---|
| Quiet time is not counted | 100 failures on day 1 of 30 and none since: MTBF reported as 0.24 h, correct is 7.2 h |
| "Failures remaining" is a 114-year total for Musa-Okumoto | 772 shown, about 90 expected in the next 1,000 h |
| Short keywords match inside other words | "Validat**io**n failed" is filed under FileSystem, "Stack t**race**" under Concurrency |
| Random failures at a constant rate "fit" a growth model | 46% of 200 simulated runs, predicting up to 200,400 failures from 100 |
| Every category is highlighted when none stands out | two equal categories are both keystone and bridge, with a betweenness of 0 |
| Strong links count as long distances | a hub that connects two others scores a betweenness of 0 |
| Cascade confidence is a share of all cascades | B follows A every time: confidence 50% |
| Issue counts ignore trimming | shares of two issues add up to 198% |

## What Changes

- The observation period ends when the data is read, not at the last failure. Forecasts start from that moment.
- Models report the failures expected in the forecast period. **BREAKING**: `total_expected_failures` is `null` for Musa-Okumoto.
- A model is only reported when reliability growth is statistically significant (95%).
- Keywords of up to 3 characters match whole words, and 4-5 characters match the start of a word.
- Keystones must score above average, and bridges must connect other categories.
- Cascade confidence is how often one category is followed by the other.
- Issue counts, samples and ignored events cover the same period as the timeline.
- Trend verdicts do not compare runs measured in the old way with new ones.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `failure-categorization`: short keywords match words
- `reliability-forecast`: observation period and expected failures
- `failure-network`: highlighting and cascade confidence
- `issue-insights`: counts match the analysed period
- `analysis-history`: comparable runs
- `dashboard`: shows expected failures

## Impact

`modeler/`, `web/api/main.py`, Dashboard and the default failure categories. Reported MTBF rises for sources with quiet time since their last failure. Existing installations keep their own category rules.
