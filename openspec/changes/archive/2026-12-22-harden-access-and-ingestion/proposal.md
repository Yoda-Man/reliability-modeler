# Proposal

## Why

The same review found ways to lose data or credentials that no test covered.

| Problem | Evidence |
|---|---|
| The Sentry token follows redirects to any server | a second server received `Bearer SECRET` |
| Other websites can act with the user's login | browsers add the saved login to a form posted from any page, enough to delete history older than 7 days |
| A connection that drops during a response is not retried | the request fails with an internal error |
| Projects that cannot be read disappear silently | a refused project is missing without a word, and if all are refused the user is told there are no failures |
| Everyone using the UI shares 30 requests a minute | five open tabs use a third of it on status checks alone |

## What Changes

- Redirects are followed only within the same server or between sentry.io servers, never to an unencrypted address.
- The UI refuses changes that a browser sends from another website.
- Interrupted responses are retried like other temporary failures.
- Missing projects are listed in a warning. If none can be read, the reason is returned.
- The default request limit is 120 a minute.
- The UI and API accept the same request identifiers, so one identifier finds both log entries.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sentry-connection`: the token stays with Sentry
- `failure-ingestion`: interruptions and missing projects
- `access-control`: requests from other websites
- `service-health`: one identifier for UI and API

## Impact

`modeler/sentry.py`, `web/api/main.py`, the UI proxy and the default configuration. Scripts that call the UI are not affected: only browsers send the headers that are checked.
