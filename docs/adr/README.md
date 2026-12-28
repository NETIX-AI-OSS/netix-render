# Architecture decision records: netix-render

Repo-scoped engineering decisions for `netix-render`.

## Index

| Number | Title | Decision in one line |
|---|---|---|
| [0001](0001-in-process-pydantic-html-renderer.md) | In-process Python HTML/email renderer with strict Pydantic contracts and synced brand tokens | Render reports and emails directly in Python without a Node/browser sidecar, validating inputs via Pydantic and synced design tokens. |
