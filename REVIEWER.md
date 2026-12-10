# Review guide: netix-render

## What this is
Public (AGPL) Python 3.14 library that turns validated data into HTML: brand tokens, the
`ReportDocument` report renderer (web page and email-inlined variants) and the registered
transactional email templates with plain-text alternatives, in seven locales with RTL for
Arabic. Rendering runs in-process inside report-engine, ml-engine and notification-service,
pinned by git tag. Payload strings come from tenants, users and AI output, so a bug here is
HTML injection in a customer's mailbox, a broken email in Gmail, or a sender whose old payload
stops validating.

## Map
- `netix_render/__init__.py` public API: `render_report`, `render_email`, `render_email_template`, `TEMPLATES`, `ReportDocument`, `tokens`
- `netix_render/renderer.py` the shared `SandboxedEnvironment` (`environment()`), filters, chart globals, `render_report` / `render_email`
- `netix_render/schema.py` the `ReportDocument` contract; `netix_render/email/schema.py` email contracts, `_safe_link`, `Locale`
- `netix_render/email/registry.py` template registry and `render_email_template`; `netix_render/email/strings.py` email chrome per locale
- `netix_render/report_locale.py`, `netix_render/management_locale.py` report labels, dates, `isolate_value`
- `netix_render/charts.py` SVG generators; `netix_render/pages.py`, `netix_render/management.py` multipage and community reports
- `netix_render/templates/email/`, `netix_render/templates/reports/` Jinja templates; `netix_render/tokens.json` brand tokens; `netix_render/DESIGN.md` shipped design guide
- `tests/snapshots/` golden HTML; `tests/fixtures/` sample report documents; `tests/support.py` snapshot helper

## Invariants
- INV-1 Rendering stays sandboxed and escaped: HTML templates render through `SandboxedEnvironment` with `autoescape=True`; only the `.txt.j2` environment in `netix_render/email/registry.py` disables escaping. `Markup(...)` and `| safe` wrap only markup this package builds from escaped input (`charts.py`, `bold_markup`, token-built style attributes), never a payload field. Why: payloads carry tenant names, alarm text and AI-written insight. Check: `rg -n "Markup\(|\| *safe|autoescape" netix_render` and confirm each new hit's input is escaped first.
- INV-2 Every URL a template places in `href` passes `_safe_link` through a `field_validator`, which rejects `javascript`, `vbscript`, `data` and `file` schemes. Why: escaping protects the attribute boundary, not an active URI (#10). Check: a new URL field in `netix_render/email/schema.py` has a validator calling `_safe_link`; `tests/test_email_templates.py` parametrises it in the unsafe-link tests.
- INV-3 Contracts are strict and additive. Every model extends `StrictModel` (or sets `extra="forbid"`); a new field on an existing template is optional with a default so an older sender still validates, and no field is renamed or removed without a minor version bump and a README note. Why: v0.1.6 kept v0.1.5 `offline_daily_report` senders valid (`test_offline_daily_report_legacy_015_context_still_validates_and_renders`); consumers pin different tags. Check: new fields in `netix_render/schema.py` or `netix_render/email/schema.py` have defaults.
- INV-4 Every email locale has complete chrome: each key in the `en` block of `netix_render/email/strings.py` exists in all seven locales with the same `{placeholders}`, `Locale` lists exactly the supported codes, and templates wrap self-contained values (dates, file names, numbers) in the `isolate_value` filter for RTL. Why: `test_every_supported_locale_has_complete_chrome_and_matching_placeholders` fails, and a missing key shows English or a raw key in a customer email. Check: `rg -n "\"<new_key>\"" netix_render/email/strings.py` shows seven hits.
- INV-5 Emails stay email-safe: no `<svg>` in email output, no external asset except the org logo, styles inlined by `css-inline`, rendered HTML under the Gmail clip limit, and `tokens.email.frame_width` at most 640. Why: `test_email_safety_constraints` and `test_email_frame_width_is_email_safe` guard this; clients strip SVG and clip large mails. Check: a new email template renders its sample within these tests.
- INV-6 A new email template ships all four parts: contract in `netix_render/email/schema.py`, `<id>.html.j2` extending `email/base.html.j2` plus `<id>.txt.j2`, a registry entry with description, default subject and realistic sample, and a reviewed snapshot in `tests/snapshots/`. Why: the parametrised tests iterate `TEMPLATES`, and the template id is the API string consumers send. Check: `ls netix_render/templates/email/<id>.*` shows both files.
- INV-7 Brand colours come from `netix_render/tokens.json` only, and a colour with a `source.hsl` entry changes together with that source. New email template colours reference `tokens.*`, not a raw hex. Why: `tests/test_tokens.py` checks the hex values against their HSL sources, which mirror the frontend token source (#5). Check: `rg -n "#[0-9a-fA-F]{6}" <changed email template>` adds nothing.
- INV-8 Availability and SLA percentages are floored, not rounded (`_percent_text(..., floor=True)`). Why: a rounded 98.96 reads 99.0 and makes a missed target look met. Check: a new percentage shown against a target uses `floor=True`.
- INV-9 Template data files ship: anything new under `netix_render/` that is not Python is covered by `[tool.setuptools.package-data]` in `pyproject.toml`, and a new subpackage is added to `packages`. Why: tests run from source and pass while the installed wheel misses the file. Check: `rg -n "package-data" -A2 pyproject.toml`.
- INV-10 A release bumps `version` in `pyproject.toml` and updates the README's version notes; consumers pin `vX.Y.Z` tags. Why: report-engine, ml-engine and notification-service pin different tags and read the README to know what a tag accepts. Check: `git diff <base> -- pyproject.toml README.md`.

## Quality checks
- Q-1 A rendering change updates snapshots with `UPDATE_SNAPSHOTS=1` and the PR shows the snapshot diff; a snapshot change with no template or data change is suspicious.
- Q-2 Callers supply localized body text; the package translates only chrome and default subjects. New user-facing chrome text goes into `strings.py`, not into a template literal.
- Q-3 Numbers and dates in reports use the locale helpers (`chart_value`, `display_datetime`) rather than Python formatting in templates.
- Q-4 Count and list limits on payload fields (`Field(ge=0)`, `max_length`) are kept or added so an oversized payload fails validation instead of producing a clipped email.
- Q-5 Ruff, `ruff format --check` and mypy are clean; one-line `#` comments.

## Cross-repo contracts
- Consumers pin a tag: report-engine and ml-engine (reports, `documents.*` tools), notification-service (transactional email). data-service builds the offline report payloads with flat `language` and `organization_name` keys.
- The template ids in `TEMPLATES` and the field names of each contract are the wire API those services send.
- `netix_render/tokens.json` mirrors the NETIX frontend token source; the workspace token check reads its `source.hsl` block.

## Verify
- `uv sync --locked --all-groups` first.
- `uv run pytest tests/test_email_templates.py -q` for email changes; `uv run pytest -q` for everything.
- `UPDATE_SNAPSHOTS=1 uv run pytest` to regenerate snapshots, then review the diff.
- `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`.

## Do not flag
- `tests/snapshots/*.html`: generated golden output; review it only as evidence of the template change.
- `| safe` on token-built `style="..."` strings in `offline_monthly_report.html.j2`: values come from `tokens.json`.
- `autoescape=False` in the text environment: it renders plain-text alternatives only.
- Sample data such as `Acme Facilities` and `example.invalid` links in the registry: fictional by design.
- Raw hex colours already in the report templates under `netix_render/templates/reports/` (verbatim from the original report engine); flag only new ones in email templates.
- `uv.lock` churn.
