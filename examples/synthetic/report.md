# Government Watch · C\-999

Source wording, review outcomes, and limitations in one place.

**Synthetic example · Fixture replay · Alpha 0\.1\.0a1**

Recorded example responses were replayed. No live model review was performed.

**Illustrative fixture only.** The text below is synthetic and does not describe an actual bill.

## Findings ready for review

The configured review completed for the supplied scope. Read each finding beside its exact evidence.

| Review count | Total |
| --- | ---: |
| Proposed candidates | 5 |
| Accepted by checks | 4 |
| Held or rejected | 1 |
| Unreviewed candidates | 0 |

## The compared versions

| Metadata | Earlier version | Later version |
| --- | --- | --- |
| Version | Synthetic draft A | Synthetic draft B |
| Published | 2024\-01\-01 | 2024\-02\-01 |
| Bill | C\-999 | C\-999 |
| Parliament | 44 | 44 |
| Session | 1 | 1 |
| Language | en | en |
| Supplied completeness | complete | complete |

Earlier source: [Open supplied source URL](<https://example.invalid/synthetic/bill/draft-a>)

Later source: [Open supplied source URL](<https://example.invalid/synthetic/bill/draft-b>)

**Declared scope:** full\_bill · Complete invented five\-clause demonstration\. No real bill, government policy, or current law is represented\.

Source URLs are supplied metadata. This report does not establish that the text was downloaded from those URLs, is authentic, or states the law currently in force.

Completeness refers to the declared supplied scope and is asserted by the supplier. Accepted findings compare bill wording; they do not establish legal effects.

## Approved findings

Priority indicates where to focus review. It is not a legal conclusion, risk score, or prediction.

### 1. Proposed maximum reporting penalty rises from $5,000 to $50,000

**high review priority** · Enforcement and penalties · rewording

**What changed:** The revised draft raises the proposed maximum administrative monetary penalty for failing to submit the section 2 report from $5,000 to $50,000\.

**Why it may matter:** The change would increase the stated maximum monetary exposure for that reporting failure\.

#### Before · Clause 3

```text
3. The maximum administrative monetary penalty for failure to submit the report required by section 2 is $5,000.
```

Source characters 236–348 · Unicode code points; end exclusive

#### After · Clause 3

```text
3. The maximum administrative monetary penalty for failure to submit the report required by section 2 is $50,000.
```

Source characters 235–348 · Unicode code points; end exclusive

Finding: penalty\-ceiling

Finding SHA-256: 337fa415c6dcb233db2d188c651abd7b03f2301dbc199214e3262fb005158191

### 2. Proposed covered\-provider threshold falls from 100,000 users to 10,000

**medium review priority** · Scope and definitions · rewording

**What changed:** The revised draft lowers the active\-user threshold in the definition of covered provider from more than 100,000 to more than 10,000\.

**Why it may matter:** The lower proposed threshold would bring providers within the newly covered range into the reporting requirement in clause 2\.

#### Before · Clause 1

```text
1. In this Act, "covered provider" means a provider with more than 100,000 active users.
```

Source characters 33–121 · Unicode code points; end exclusive

#### After · Clause 1

```text
1. In this Act, "covered provider" means a provider with more than 10,000 active users.
```

Source characters 33–120 · Unicode code points; end exclusive

**Supporting context · old · Reporting requirement using the old defined term**

```text
2. A covered provider must submit an annual compliance report within 60 days after the end of each calendar year.
```

**Supporting context · new · Reporting requirement using the revised defined term**

```text
2. A covered provider must submit an annual compliance report within 30 days after the end of each calendar year.
```

Finding: provider\-threshold

Finding SHA-256: 69b3c41dc7db384fbfcde83689a0652f691ea6aa9af64253f2618d96fd9d3ada

### 3. Proposed annual reporting period shortens from 60 days to 30

**medium review priority** · Rights, duties and permissions · rewording

**What changed:** The revised draft changes the deadline for the annual compliance report from 60 days to 30 days after the end of each calendar year\.

**Why it may matter:** The revised proposal would give covered providers fewer days after year\-end to submit the report\.

#### Before · Clause 2

```text
2. A covered provider must submit an annual compliance report within 60 days after the end of each calendar year.
```

Source characters 122–235 · Unicode code points; end exclusive

#### After · Clause 2

```text
2. A covered provider must submit an annual compliance report within 30 days after the end of each calendar year.
```

Source characters 121–234 · Unicode code points; end exclusive

Finding: reporting\-deadline

Finding SHA-256: 6df2ebee935c4ef13d8b5650839a5f6fdd82cb2763f4f1cb9bd1f8277fb13835

### 4. Proposed commencement changes from assent to a date fixed by order

**medium review priority** · Commencement and transition · rewording

**What changed:** The revised draft replaces commencement on assent with commencement on a date fixed by order of the Governor in Council\.

**Why it may matter:** The stated commencement trigger would depend on an order instead of assent alone\.

#### Before · Clause 4

```text
4. This Act comes into force on assent.
```

Source characters 349–388 · Unicode code points; end exclusive

#### After · Clause 4

```text
4. This Act comes into force on a date fixed by order of the Governor in Council.
```

Source characters 349–430 · Unicode code points; end exclusive

Finding: commencement\-trigger

Finding SHA-256: 5d73518d752a076bb7cdb2b0dc39107f4cff620bc70a5f095aa407151002486a

## Held and rejected candidates

These candidates are not approved findings and are excluded from the findings above.

### Candidate bad\-negation\-omitted · not accepted

- real\_change: Both complete clause 5 sentences deny authority to disclose; the wording is not the claimed substantive reversal\.
- context\_preserved: The new quotation omits the preceding words "No requirement in this Act", which negate the selected substring\.
- summary\_accurate: The headline and summary claim permission that the complete new sentence expressly denies\.
- priority\_defensible: The asserted high\-priority permission change is not supported by either complete clause\.
- significance\_grounded: The sentence asserts a new permission contradicted by the new clause\.
- Auditor rejected the finding
- real change: Both complete clause 5 sentences deny authority to disclose; the wording is not the claimed substantive reversal\.
- context preserved: The new quotation omits the preceding words "No requirement in this Act", which negate the selected substring\.
- summary accurate: The headline and summary claim permission that the complete new sentence expressly denies\.
- priority defensible: The asserted high\-priority permission change is not supported by either complete clause\.
- significance grounded: The sentence asserts a new permission contradicted by the new clause\.

Reviewer suggestion, not an applied correction: Remove this candidate because both versions deny authority to disclose personal information\.

## Coverage and limitations

- Supplied scope marked complete: **Yes**.
- Analyst reported coverage complete: **Yes**.
- Candidate limit reached: **No**.
- Synthetic demonstration: this is not an actual bill or government action\.
- Offline replay of assistant\-authored expected fixtures\. No live model analysis or independent semantic validation occurred\.
- This compares wording within the supplied scope\. It does not determine current law, constitutionality, legal effect, intent, or personal consequences\.
- Publication labels, dates, source URLs and completeness are supplied metadata\. The comparison engine does not independently download or authenticate the sources\.
- Exact quotation checks establish text membership, not semantic correctness\. A semantic review may share an analyst's blind spots and does not establish recall\.
- No verified findings means that no candidate passed the configured checks; it is not proof that there are no significant changes\.
- Clause labels are analyst annotations; source spans are computed from the supplied text\.

## Record and provenance

Hashes identify the supplied bytes or structured records used by this run; they do not authenticate the source or prove an interpretation.

- Comparison ID: synthetic\-covered\-provider\-demo
- Pair SHA-256: 95458fbc57a28923cbb0bae3b6ff67c66f88da2e4d9a24d94981ac31c5f88f26
- Earlier source SHA-256: 9dbe99a46708f13f73710d463df61f10aedf19e4f075844953cfa81aae0111f5
- Later source SHA-256: b331a472955964d59c25344218a49a82443cfa8f897f304d8edab97d94cfb9c4
- Schema / tool version: 1\.0 / 0\.1\.0a1

### Run metadata

```text
{
  "api_calls": 0,
  "live_model_evaluated": false,
  "method": "assistant-authored expected fixture replay"
}
```

Government Watch alpha · A reproducible wording review, not a legal-effect determination. All approved findings remain visible in this report.
