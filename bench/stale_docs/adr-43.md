# ADR-43: Dates are parsed with strptime

- Status: Accepted
- Decision ID: D43

## Decision

Parse dates from requests with datetime.strptime(text, '%Y-%m-%d').

## Applies when

Code turns a date string from a request into a date.
