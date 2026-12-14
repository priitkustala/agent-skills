# Cross-vendor review

Producer: <claude or codex: the vendor whose tool wrote the change>
Reviewer: <the other vendor: codex or claude>
Model: <the model as the reviewer's tool reported it, or: not reported by the tool>
Base: <full commit hash of the base>
Head: <full commit hash of the head>
Status: <PASS, FAIL or SKIP>
Reason: <SKIP only: why the review did not happen>
Reviewed at: <UTC time, YYYY-MM-DDTHH:MM:SSZ>
Command: <the reviewer command as started, without the prompt>

## Findings

- <CRITICAL, SERIOUS or MINOR> <file>:<line> <one sentence>

(One line per finding the reviewer gave. "None." when it gave none; "None: the review did not
complete." on a SKIP.)

## Reviewer's reply

(The reviewer's reply as it came, in a fenced block. On a SKIP after the tool ran, its standard
output and standard error, under their own headings. "No reply." when the tool did not run.)

<!--
How the status is set:
- PASS (exit 0): the reply has the verdict PASS and no CRITICAL or SERIOUS finding.
- FAIL (exit 1): the verdict is FAIL, or there is a CRITICAL or SERIOUS finding whatever the
  verdict says. Exit 1 is only ever a completed review.
- SKIP (exit 2): the review did not complete: the tool is not on PATH, it exited non-zero (not
  signed in, limit reached, any error) or timed out; it printed an error line or its reply does
  not say the run succeeded; its reply is not in the answer form (a line with a word of the
  form in another presentation, a FINDING line that cannot be read, no VERDICT line or more than
  one, a FINDING line after it, a line repeated from the prompt; quoted in the reason); the
  diff is empty, not UTF-8, or longer than 400,000 characters.
A bad command, input or target, or a git error (exit 3) writes no file; an older findings file
at the path is left as it was, and the error line says so. A write that fails after the
reviewer ran is exit 3 too: the error line names the cause and says the files of this run may
be incomplete.
The run log beside this file (same name, ending .log) has one line per attempted reviewer
command: UTC time, command, the exit code or the reason no process was started, and the names
of the two files that keep the tool's raw standard output and standard error (the log's name
with its ending, .log by default, replaced by .stdout.txt and .stderr.txt). A run that writes this file writes those two
as well, empty when the tool was not started.
-->
