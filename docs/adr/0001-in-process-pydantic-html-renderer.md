# 0001. In-process Python HTML/email renderer with strict Pydantic contracts and synced brand tokens

Status: accepted. Recorded on 2026-12-29 from the code.

## Context

Python backend services generate transactional emails and structured facility reports that must share visual branding with the web design system while staying deterministic, fast, and deployable in air-gapped environments.

## Decision

`netix-render` is a pure in-process Python rendering library backed by strict Pydantic input schemas (`netix_render/schema.py`, `netix_render/email/schema.py`) and a checked brand token subset (`netix_render/tokens.json`), rather than a separate Node.js or headless-browser rendering microservice.

## Consequences

- Callers get deterministic HTML/email output in-process with zero network hops, zero sidecar lifecycle, and strict schema validation before rendering.
- Never hand-edit `netix_render/tokens.json` out of band; keep it synchronized with the upstream design-token source of truth.
- Email formatting rules such as rounding SLA percentages down (`_percent_text` in `netix_render/email/schema.py`) live in the transactional email availability/SLA models rather than being reimplemented per caller.
- Trade-off: HTML/CSS templates must remain compatible with Python PDF/email engines rather than relying on client-side JavaScript rendering.

## Considered

Running a headless Chromium / React SSR sidecar service (rejected: heavy memory footprint, extra failure mode, and harder air-gapped packaging).

## Where it shows

- `netix_render/schema.py`
- `netix_render/email/schema.py` (`_percent_text`)
- `netix_render/tokens.json`
