# Video script

One moment, under five minutes: a pull request is blocked because the team had reversed the rule it follows; the fix merges; `precedent explain` shows why; and Meko is what makes it work.

Everything shown is real: pull request #3 on the public repository and its two check runs, the Meko portal with the account name replaced, rows read from the datapack's Postgres, and recorded output from `python -m demo.freshness_story` and `bench/results/`. The narration is synthesised speech.

| # | Seconds | On screen | Narration |
|---|---|---|---|
| 1 | 0 to 16 | Real GitHub Actions page: the review check failed on pull request #3, with Precedent's report (BLOCK, K02, line, rule, why). | This pull request was just blocked. An AI coding agent wrote it, and it stores customers' API keys with a method this team stopped using after a security review. The check names the decision, the line, and the reason. This is Precedent, built on the Meko context engine. |
| 2 | 16 to 43 | The stale rules file and the code the agent wrote; then four rules files, one updated, and the drift result (45 of 60 against 0 of 15). | Why did the agent write that? Because its rules file told it to. The team had changed the rule, but teams use several coding tools, each with its own rules file, and the change reached only one of them. We tested exactly that, and registered the plan first. Fifteen decisions reversed, each written into one of four files. Agents wrote code to a reversed rule on forty five tickets out of sixty. All four noticed that the files disagreed, and followed their own file anyway. |
| 3 | 43 to 62 | The Precedent brief and the scrypt code; the passing check; the merged pull request with its red and green commits. | Now the fix. The agent asks Precedent for a brief. The brief carries the rule that is in force, and not the one it replaced. The agent rewrites the change, the same check passes, and the pull request is merged. In that test, the agent with a brief got all fifteen right, with the same stale rules file in front of it. |
| 4 | 62 to 72 | Terminal: `precedent explain K02`. | Anyone can ask why. One command shows the decision's whole trail: what it replaced, who recorded it and why, the change that broke it, and the traces to open. |
| 5 | 72 to 87 | Meko portal: the review conversation with its decision trace; then real rows from the ledger tables in the datapack's Postgres. | All of it runs on one Meko datapack. Every review is a stored conversation with its decision trace. And the ledger, which says what is in force and what replaced what, is a set of tables in the datapack's own Postgres, right next to the memory it governs. |
| 6 | 87 to 106 | Meko portal: the self-learning view (0.21 to 0.83); then the cross-agent run, step by step. | Meko's self-learning shows the loop closing. An agent searched for a decision that did not exist yet, and scored a weak zero point two one. After the decision was recorded, Meko's own replay scored zero point eight three. And a decision learned in one tool's session reaches every other agent's next brief, on the same account or a teammate's. |
| 7 | 106 to 121 | Three tiles: 45 of 60 to 0 of 15; 14 of 145 to 0; 2.2x. | Three numbers. Forty five of sixty tickets written to a reversed rule, against none of fifteen with Precedent. Fourteen team decisions broken by agents with no shared context, against none. And less than half the prompt tokens of a complete rules file. |
| 8 | 121 to 133 | The guided demo page, then the closing card. | You can try a ticket in your browser, with nothing to install, or run the story live against your own Meko datapack in about a minute. Precedent. When your team changes a rule, your A I coding agents find out. |

Total: 2 min 13 s.

## Recording a human voice-over

The narration above is synthesised. A person can replace it: read each row of the Narration column into one audio file per row, keep the row order, and rebuild the video so that each scene lasts as long as its recording. Nothing on screen needs to change. Until someone records it, the synthesised narration stays.
