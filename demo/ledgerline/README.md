# ledgerline

A deliberately small invoicing service used as the demo project for Precedent.
Pure standard library, no web framework: handlers are functions that take a
request dict and return a response dict, so the test suite runs in under a second.

    python -m pytest -q

Team standards for this codebase are NOT kept in this repository. They live in the
team's Meko datapack and are served to every coding agent by Precedent.
