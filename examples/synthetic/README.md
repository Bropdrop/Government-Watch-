# Synthetic offline demonstration

This invented five-clause bill demonstrates the validation workflow. It is not
a real Canadian bill, government policy, or statement of law. Dates, identifiers
and `example.invalid` URLs are test metadata.

The candidates and audit responses are **assistant-authored expected fixture
results**. No independent human review or live model API evaluation produced
them. Replaying them demonstrates application behavior, not model accuracy.

Expected result: five proposed candidates, four approved and one rejected.

The four supported examples concern a proposed penalty ceiling, a definition
threshold, a reporting deadline, and a commencement trigger. The deliberately
bad candidate `bad-negation-omitted` quotes the exact substring `authorizes
disclosure of personal information.` while omitting the preceding negation.
The substring check succeeds; the supplied semantic audit rejects it because
the whole sentence denies that authority. This shows why literal evidence
matching is necessary but insufficient.

`audits.json` binds the expected responses to the canonical SHA-256 of the whole
pair and each finding. Hashes provide content binding; they do not establish
independent review or authenticate an author.

For a real, narrowly scoped historical example with official source snapshots,
see [../real/README.md](../real/README.md).
