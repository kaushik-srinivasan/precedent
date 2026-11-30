# Video script

One moment, under five minutes: a pull request is blocked because the team had reversed the rule it follows; the fix merges; `precedent explain` shows why; and Meko is what makes it work.

Everything shown is real: pull request #3 on the public repository and its two check runs, the Meko portal with the account name replaced, rows read from the datapack's Postgres, and recorded output from `python -m demo.freshness_story` and `bench/results/`. The narration is synthesised speech.

| # | Seconds | On screen | Narration |
|---|---|---|---|
| 1 | 0 to 19 | Real GitHub Actions page: the review check failed on pull request #3, with Precedent's report (BLOCK, K02, line, rule, why). Then the stale rules file next to the code the agent wrote. | This pull request was just blocked. An AI coding agent wrote it, and it stores customers' API keys with a method this team stopped using after a security review. The agent did what its rules file said. The team had changed the rule, and nobody had updated that file. The check names the decision, the line, and the reason. |
| 2 | 19 to 36 | The Precedent brief and the scrypt code; the passing check; the merged pull request with its red and green commits. | Now the fix. The agent asks Precedent for a brief. The brief carries the rule that is in force, and not the one it replaced. The agent rewrites the change, the same check turns green, and the pull request is merged. This is Precedent, built on the Meko context engine. |
| 3 | 36 to 51 | Terminal: `precedent explain K02`. | Anyone can ask why. One command shows the decision's whole trail: what it replaced, who recorded it and why, the change that broke it, and the traces to open. It is read from the ledger and from Meko's stored traces, so the answer is the record, not a guess. |
| 4 | 51 to 77 | Meko portal: the review conversation with its decision trace. Rows from the ledger tables in the datapack's Postgres. Meko portal: the self-learning view (0.21 to 0.83). | All of it runs on one Meko datapack. Every review is a stored conversation with its decision trace. The ledger, which says what is in force and what replaced what, is a set of tables in the datapack's own Postgres, next to the memory it governs. And Meko's self-learning shows the loop closing: a search for a decision that did not exist yet scored zero point two one, and after the decision was recorded, Meko's own replay scored zero point eight three. |
| 4b | 77 to 89 | The cross-agent run, step by step: a decision recorded in one tool, enforced and followed by the others. | And memory is shared. A decision learned in one tool's session reaches every other agent's next brief. A maintainer promotes it to Meko's collective memory, and a teammate on a separate account is held to it too. |
| 5 | 89 to 114 | Four rules files, one updated, and the drift result: 45 of 60 against 0 of 15. | One number. Teams use several coding tools, each with its own rules file, and a change usually reaches one of them. We registered a test of exactly that before running it. Fifteen decisions reversed, each written into one of four files. Agents wrote code to a reversed rule on forty five tickets out of sixty. All four noticed that the files disagreed, and followed their own file anyway. With a Precedent brief: none of fifteen. |
| 6 | 114 to 126 | The guided demo page, then the closing card with the links. | You can try a ticket in your browser, with nothing to install, or run the story live against your own Meko datapack in about a minute. Precedent. When your team changes a rule, your A I coding agents find out. |

Total: 2 min 5 s.

## Recording a human voice-over

The narration above is synthesised. A person can replace it: read each row of the Narration column into one audio file per row, keep the row order, and rebuild the video so that each scene lasts as long as its recording. Nothing on screen needs to change. Until someone records it, the synthesised narration stays.
