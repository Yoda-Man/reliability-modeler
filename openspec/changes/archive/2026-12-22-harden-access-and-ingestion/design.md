# Design

## Context

The UI uses HTTP Basic authentication, which browsers attach to every request for the site, whoever caused it. The Sentry client uses the standard library, which re-sends all headers when redirected.

## Goals / Non-Goals

**Goals:** close the gaps in the proposal without new dependencies or settings.

**Non-Goals:** user accounts, roles or single sign-on.

## Decisions

- **Check `Sec-Fetch-Site`, and `Origin` for older browsers, instead of adding CSRF tokens.** Browsers set these headers and pages cannot forge them. No state is needed and scripts keep working.
- **Stop on a foreign redirect instead of following it without the token.** The answer could not be trusted, and an explicit error points to the wrong address setting.
- **Raise the shared limit to 120 instead of removing it.** Without a trusted proxy the API cannot tell users apart.

## Risks / Trade-offs

- A self-hosted Sentry that redirects to another host name stops working → the error names the setting to correct.
