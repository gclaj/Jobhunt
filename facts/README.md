# Canonical fact base

Everything the generator is allowed to say about you lives in this directory.
The contract is simple: **if a claim is not in these files, it cannot appear in
a cover letter or resume variant.** The pipeline enforces this with a grounding
check after generation — ungrounded claims trigger a repair pass, and anything
still ungrounded is listed in the output so you can catch it before sending.

Files:

- `profile.yaml` — structured facts: contact, roles, skills, certifications,
  education, and STAR stories. This is the primary source for scoring and for
  the cover-letter generator.
- `resume_master.md` — your full master resume in Markdown. Resume variants are
  produced by *selecting and reordering* from this file, never by adding to it.

Replace every `TODO:` placeholder before running the pipeline for real —
`jobhunt init` will warn you about any that remain.

Keep facts honest and specific (numbers, scope, outcomes). The generator is
only as credible as this directory.
