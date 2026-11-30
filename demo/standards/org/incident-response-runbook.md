# Incident Response Runbook

This runbook governs every production incident at Ledgerline, across engineering, SRE, support, and security. It applies to any degradation of a customer-facing system, regardless of whether the cause is known. When in doubt, declare an incident — a false alarm costs minutes, a missed one costs customers.

## Severity Levels

| Level | Definition | Examples | First response |
|---|---|---|---|
| SEV1 | Complete outage or data-integrity risk | Ledger writes failing, auth down for all tenants, suspected breach | Page on-call immediately; IC in seat within 5 min |
| SEV2 | Major function degraded, partial workaround | Reconciliation delayed, one region slow, elevated error rate on checkout | Page on-call; IC within 15 min |
| SEV3 | Limited impact, single tenant or non-core path | One customer's export failing, admin console glitch | Ticket to on-call queue; acknowledge within 1 hour |
| SEV4 | Cosmetic or low urgency | Misaligned dashboard label, stale help text | Backlog; triage within 2 business days |

Only the Incident Commander sets or changes severity. A downgrade requires two responders to agree and must be recorded in the channel. Default upward: if two levels seem plausible, take the higher one and reassess at every update.

## Roles

- **Incident Commander (IC)** — owns decisions and coordination, never touches a keyboard to debug. The IC is the single point of accountability and the only person who declares resolution.
- **Operations Lead** — hands on the system, directs the technical responders, reports findings to the IC.
- **Communications Lead** — owns the customer status page, support macros, and executive updates.
- **Scribe** — keeps the running record of decisions, hypotheses, and action items in the incident channel.
- **Executive Sponsor** — SEV1 only; clears organizational blockers and handles legal, regulatory, and key-account contact.

The IC and Operations Lead must always be different people. Handoffs require a spoken readback and a Scribe entry naming the outgoing and incoming owner. Anyone may declare an incident; PagerDuty assigns the IC from the on-call rotation, and if no one claims the role within 5 minutes the page escalates to the next responder in the rotation automatically.

## Communication Cadence

Paging runs through PagerDuty, coordination through the `#incident-live` Slack channel, live discussion on a Zoom bridge for SEV1 and SEV2, and customer messaging on status.ledgerline.com.

- **SEV1** — first update within 15 minutes of declaration, then every 30 minutes until mitigated, then every 60 minutes until resolved. An executive bridge opens at the 30-minute mark.
- **SEV2** — first update within 30 minutes, then every 60 minutes.
- **SEV3** — one update per business day on the support ticket.
- **SEV4** — weekly summary only.

The Communications Lead posts updates, never the IC, so the IC stays free to decide. A "no new information, still investigating" update is always better than silence; a SEV1 with no channel update for 30 minutes triggers automatic escalation. Customer-facing status changes go out within 20 minutes for SEV1 and 60 minutes for SEV2.

## Escalation

Escalation is time-based and technical, and it is never a punishment. Early escalation is explicitly praised in postmortems; late escalation is the finding.

- **Time-based:** a SEV1 not mitigated within 60 minutes escalates to the Director of Engineering, 120 minutes to the CTO, and 240 minutes to the CEO. A SEV2 open for 4 hours escalates to the Director of Engineering.
- **Technical:** if responders have spent 20 minutes without a working hypothesis, the Operations Lead pulls the service owner through a PagerDuty override rather than continuing to guess.
- **Security:** any suspected breach pages Security on-call and the CISO immediately and in parallel with the incident, without waiting for confirmation.
- **Customer and regulatory:** for any SEV1, the Communications Lead engages Legal within 30 minutes.

If the correct escalation path is unclear, page the Director of Engineering directly and let them route it.

## Stand-down and Follow-up

Mitigation is not resolution. The IC declares an incident resolved only after the system has been stable for 60 continuous minutes and monitoring confirms normal behavior. Every SEV1 and SEV2 gets a blameless postmortem within 5 business days, with action items that each carry a named owner and a due date, tracked in Jira and reviewed at the weekly reliability meeting. SEV1 postmortems are circulated to the entire engineering organization. The goal is a system that fails less often and recovers faster, not a person to blame.
