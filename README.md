# Government Watch 🔎

**Follow changes to proposed law. Inspect the evidence.**

Government Watch is an open-source alpha for comparing two supplied versions
of the same Canadian federal bill. It is being built around exact quotations,
independent code checks, a separate semantic review, and explicit coverage and
legislative-status limits.

The first release targets bill-version comparison in English or French, within
one language. It does not establish the effect on existing law, determine
constitutionality, or monitor all government activity.

## Initial build

- Preserve the supplied text and its source metadata.
- Propose changes to powers, duties, privacy, oversight, eligibility, penalties,
  definitions and commencement.
- Check exact quotation locations in code before semantic review.
- Record accepted, rejected and unresolved findings separately.
- Generate JSON, Markdown and a standalone HTML evidence report.
- Provide an offline demonstration and optional bounded model analysis.

Implementation and validation are in progress. This file will be updated with
the runnable commands and measured validation results before the alpha is
declared ready. See [the implementation contract](docs/IMPLEMENTATION.md).

Source URLs and bill status supplied by a caller are not automatically verified.
Model review is a judgment, not proof of a legal effect. The project applies the
same evidence standards to every party and government.

MIT-licensed code. Source publications retain their own applicable terms.

