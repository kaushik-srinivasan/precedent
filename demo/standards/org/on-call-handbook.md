# Ledgerline On-Call Handbook

This handbook is the operating standard for every Ledgerline engineer who takes on-call in Platform, Payments, or Risk. Reliability Engineering owns it; Engineering and People Ops review it quarterly.

## 1. Rotation

Rotations run Monday to Monday and are scheduled in PagerDuty. Each rotation has one primary and one secondary. The primary is first responder and incident owner; the secondary backs up, handles overflow, and covers rest breaks.

Engineers take at most one primary rotation every six weeks and never two consecutive weeks. New engineers shadow two full rotations before joining the primary pool.

Swaps require 48 hours' notice in PagerDuty, approval from both engineers and the manager in #oncall-ops, and an updated schedule. Private swaps are void.

Mark leave in PagerDuty five business days ahead. The schedule owner must find cover; if none exists, the engineering manager takes primary.

## 2. Handover

Hold a 30-minute handover call every Monday. Outgoing and incoming primary attend; the secondary joins. Use the fixed agenda: open incidents, risky changes, noisy alerts, access gaps, and follow-ups.

Post written handover in #oncall-handover before the call: open incidents, at-risk changes, alert noise, access problems, and actions. No direct messages. If it is not in the channel, it did not happen.

For an in-flight Sev1 or Sev2, the outgoing primary remains incident commander until the incoming primary accepts in channel, for no more than 60 minutes.

Every action becomes a Jira ticket with one owner and a due date. A missed handover is escalated to the engineering manager the same day. The incoming primary owns the week; the outgoing primary is not a back channel.

## 3. Paging policy

Sev1: customer-facing outage, suspected data loss, or security event. Page the primary immediately; escalate to secondary after 5 minutes, manager after 10, and CTO after 15.

Sev2: degraded service with a workaround. Page the primary; secondary after 15 minutes; manager after 30.

Sev3: no customer impact. Create a Jira ticket for the next business day; do not page.

Acknowledge Sev1 within 5 minutes and Sev2 within 15. Acknowledge before investigating; this tells the team someone owns the page.

Use PagerDuty for every page. Direct messages and personal calls are backup only. If a Sev1 is unacknowledged at 10 minutes, PagerDuty places a phone call. If the secondary does not acknowledge within 10 minutes, PagerDuty escalates to the manager automatically; never wait to escalate manually.

Assign an incident commander for Sev1 and Sev2 and a communications lead for Sev1. Post a Statuspage update within 15 minutes, then every 30 minutes until resolution.

On-call engineers may pull in any engineer; the manager resolves conflicting priorities. Do not page for questions, code review, or non-urgent requests; use #help-platform.

## 4. Alert hygiene

Every alert needs an owner, runbook link, severity, and a clear action. No runbook, no page. Alerts route to a service, never to an individual.

Page on symptoms customers feel; ticket on causes. Weekly alert review lasts 30 minutes and is led by the primary. Review the ten noisiest alerts; any alert firing more than three times per week is tuned, downgraded, or deleted within five business days.

Flapping alerts get grouping and auto-resolve after 15 minutes of recovery. Maintenance windows in PagerDuty last at most four hours; longer needs manager approval and a Statuspage notice.

Silence an alert during an incident if it is noise, then file a follow-up ticket within 24 hours. Alerts untouched for 90 days are deleted. Reliability Engineering audits routes quarterly and removes stale ones.

## 5. Compensation

On-call is paid work, not volunteer goodwill. The primary receives a weekly stipend; the secondary receives half. Public holidays carry 1.5 times the stipend. People Ops publishes rates annually; side deals are prohibited.

Time off in lieu: one day for each full primary week, half a day for each secondary week. Use it within 60 days; a manager cannot refuse without a written reason.

After an interrupted night, the primary hands over to the secondary for the morning and blocks meetings until noon. This rest is not deducted from time off.

Any page requiring more than 30 minutes of work counts toward time off, even if no incident is declared. Stipends appear as a separate payroll line. Report missing payment to the manager and People Ops within one pay cycle.

Contractors follow contract terms. Unpaid on-call is never acceptable. Compensation questions go to People Ops, not the on-call channel.

## 6. Governance

Reliability Engineering owns this page and reviews it quarterly with engineering managers and People Ops. Track pages per rotation, acknowledgement time, handover completion, and alert volume.

Targets: 90% of handovers complete, median Sev1 acknowledgement under 5 minutes, and fewer than 20 pages per primary week. Exceptions need Director of Engineering approval and an appendix entry.

Repeated violations get coaching first, then the performance process.
