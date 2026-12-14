Instructions, to delete from your copy: this line and every line down to END OF INSTRUCTIONS.
Copy this file into your repository (for example `docs/review-rubric.md`), fill the last
section, remove its `(fill in)` mark, and pass the file to the runner with `--rubric`. The
reviewer reads it as written, so keep it short and concrete.

END OF INSTRUCTIONS

# Review rubric

## What to check

1. Correctness: does the change do what its code says, on every input it can get? Look for
   empty lists, zero, missing keys, None, wrong types, off-by-one ranges and unhandled errors.
2. Failure behaviour: when something goes wrong, does the change fail with a clear message, or
   does it swallow the error, guess a default or carry on with bad data?
3. Safety: secrets in code or logs, unchecked input reaching a shell, a query, a file path or
   a template, permissions widened without need.
4. Data: can the change lose, corrupt or leak stored data? Is a migration reversible?
5. Tests: is the new behaviour tested, including the failure path? Does any test only pass
   because it checks nothing?
6. Fit: does the change follow the project's own rules below?

Review the diff only. Do not ask for work outside the change.

## Severity

- CRITICAL: data loss or corruption, a security hole, a crash on the main path, or a change
  that cannot work at all. Blocks the merge.
- SERIOUS: a defect a user will hit (a crash on an edge case such as an empty list, a wrong
  result, an unhandled error), or a broken project rule. Blocks the merge.
- MINOR: naming, readability, a missing comment, a small test gap. Does not block.

When unsure between two levels, take the higher one and say why in the sentence.

## The project's own rules (fill in)

- Language and version: (for example: Python 3.11, standard library only)
- Error handling: (for example: no silent defaults; every failure names its cause)
- Tests: (for example: every new function has a unittest, including the failure path)
- Style: (for example: functions under 40 lines; no global state)
- Never allowed: (for example: network calls in tests; secrets in code)
