# Ledgerline Engineering Vendor Evaluation and Procurement Standard

This standard governs every third-party product, cloud service, and contractor that stores, processes, or can access Ledgerline Confidential or Customer Data, or that sits in a production dependency path. The Head of Engineering owns this standard; the CISO owns security approval; Legal owns contract approval. Reviews occur annually and after any material vendor change.

## 1. Vendor risk tiers

| Tier | Definition | Required review |
|---|---|---|
| 1 | Production access to Customer Data, or ability to degrade a customer-facing service | Full security questionnaire, DPA, exit plan, annual reassessment |
| 2 | Internal-only Confidential Data | 30-question form, current SOC 2 or equivalent, DPA |
| 3 | No Ledgerline data, such as a design tool | Signed attestation, annual confirmation |

Tier is set by the engineering owner and confirmed by Security. Misclassification is a process finding, not a shortcut. Rationale: controls should follow data access, not contract size.

## 2. Security questionnaire and evidence

Every Tier 1 vendor completes Ledgerline Security Questionnaire v3 in Vanta before contract signature. The questionnaire has 72 controls across access management, encryption, vulnerability management, business continuity, and subprocessor oversight. Require a SOC 2 Type II covering at least 9 consecutive months, a current ISO 27001 certificate if held, a penetration-test executive summary dated within 12 months, a subprocessor list, a business-continuity test summary within 12 months, and a cyber-insurance certificate. A bridge letter alone is not evidence.

SecurityScorecard scores below 75 trigger manual review. Any Critical or High finding blocks approval until remediated or covered by a compensating control approved by the CISO with a 90-day deadline. Medium findings need an owner and remediation date in Jira. Tier 2 completes the 30-question form and supplies a current SOC 2 or equivalent. Tier 3 signs the attestation. Refresh evidence annually and upload new SOC 2 reports within 30 days of issuance. Rationale: stale evidence hides control drift.

## 3. Data processing agreements

No production data is shared before a fully executed DPA. Use Legal's DPA template in DocuSign; vendor paper requires Legal review, not engineering review. The DPA must define controller and processor roles, confidentiality, deletion and return, audit rights, subprocessor approval, and breach notification.

Tier 1 breach notification is due within 24 hours of confirmation, with written updates every 48 hours until closure. Subprocessors require 30 days' prior notice and a right to object; an objection starts a 30-day cure period. Audit rights include an annual questionnaire plus one on-site or remote audit per 12 months with 30 days' notice. Data residency is limited to EU, UK, or US regions unless Legal and Security approve a Transfer Impact Assessment. Require AES-256 encryption at rest and TLS 1.2 or later in transit. Administrative access uses Okta SSO and MFA, reviewed quarterly. Contracts include termination for convenience on 30 days' notice and termination for cause immediately. Rationale: these clauses preserve control when the relationship changes.

## 4. Exit plans

Every Tier 1 vendor has an exit plan in Confluence before signature, owned by the engineering owner and approved by Security. The plan names the data export format, export timeline, dependency map, alternate vendor, cost, and communication owner.

The vendor must export Customer Data in CSV or JSON within 10 business days of request at no charge. Transition assistance lasts 90 days after termination. Where source code is unavailable, require source-code and configuration escrow with Codekeeper or Iron Mountain, verified annually. The vendor returns data, deletes all copies within 30 days, and certifies deletion within 45 days. Run an exit tabletop annually and a full export test every 24 months for systems marked critical. Contracts must permit a read-only archive for 90 days after termination where legally required. Rationale: an exit plan that has never been tested is only a hope.

## 5. Procurement workflow and records

Raise requests in Jira project VND and Coupa. No purchase order is issued without Security and Legal approval. Tier 1 requires two approvers: the Head of Engineering and the CISO. Review SLAs are 10 business days for Tier 1 and 5 business days for Tier 2. No production access, trial data, or sandbox containing real Customer Data is allowed before approvals.

Renewals are reviewed 90 days before expiry in Vanta; the owner confirms tier, evidence, DPA, and exit plan. Maintain the vendor register in Confluence with owner, tier, renewal date, DPA link, and exit-plan link. Procurement cannot pay an invoice without a complete vendor record. Exceptions need written CISO and Legal approval, expire after 90 days, and are logged in the risk register. Rationale: approvals must be visible before spend and access occur.

## 6. Review

Internal Audit samples 10% of Tier 1 vendors each quarter. Missed evidence or expired DPAs become remediation items with a 30-day deadline. This standard is reviewed every 12 months.
