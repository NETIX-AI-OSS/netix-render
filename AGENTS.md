# AGENTS.md

Guidance for coding agents and people working in this repository.

## What this is

Python library (`netix_render`) that turns validated data into HTML: reports for web and email, and
transactional email templates with plain-text versions in several languages. Services pin a git tag
and render in-process, so a bug reaches customers' mailboxes or makes an older sender's payload
fail validation.

## Before you change anything

Read `REVIEWER.md`: it holds the rules a reviewer applies here. Treat every `INV-n` as a
constraint.
Read `netix_render/DESIGN.md` before changing how anything looks.

## Commands

- `uv sync --locked --all-groups` installs the locked dependencies.
- `uv run pytest tests/test_email_templates.py -q` one focused file; `uv run pytest -q` runs
  everything, including the golden HTML snapshots.
- `uv run ruff check . && uv run ruff format --check .` lints and checks formatting.
- `uv run mypy` type checks; `uv build` proves the package builds.
- `UPDATE_SNAPSHOTS=1 uv run pytest` rewrites the snapshots after an intended visual change.

## Delivery workflow

- Read `REVIEWER.md` before changing anything: it holds the rules a reviewer applies here.
- Every pull request body has three sections: Summary (what changed and why), Evidence (output
  from running something, not reasoning) and Merge danger (can it be undone by reverting, and
  who is affected if it is wrong).
- This repository is public. Put no customer name, host name, internal repository name or
  internal reasoning in code, commits, issues or pull requests.
- Automated agents never merge, enable auto-merge, push to the default branch or create
  release tags.

## Traps

- Do not regenerate `tests/snapshots/` just to make a test pass. Open the changed HTML in a browser
  and check it first.
- Contracts reject unknown fields. A new field needs a default, and senders can use it only after
  they pin a tag that has it.
- A new chrome string in `netix_render/email/strings.py` needs every supported locale.
- A new non-Python file must match `package-data` in `pyproject.toml`; tests run from source and
  pass even when the wheel misses it.
- Fixtures and snapshots use fictional data only, never a renamed real customer or site.
