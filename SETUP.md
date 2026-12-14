# Applying this documentation bundle

These files are proposed updates to the existing Rad-Data repo, not a new application. Keep the repository private and organization-approved. Review the diff rather than blindly overwriting current docs; if existing Goals.md uses different casing, preserve its spelling and adjust links.

1. Copy AGENTS.md, Goals.md, CODEX_HANDOFF.md, SETUP.md and docs/ into the existing repository root on a feature branch.
2. Review `git status` and `git diff`; ensure no unrelated changes or clinical payloads. Ensure .gitignore covers local databases and sidecars, raw XML/HTML/CSV/XLSX data, logs, secrets, .env and real config. Do not blanket-ignore approved synthetic fixtures or source code. Existing tracked sensitive files require separate remediation; ignore rules do not remove history.
3. Stage only reviewed documentation and commit locally:

```sh
git switch -c docs/local-first-mvp
git add AGENTS.md Goals.md CODEX_HANDOFF.md SETUP.md docs/DATA_SOURCES.md docs/COUNTING_RULES.md docs/ARCHITECTURE.md
git diff --cached
git commit -m "Document local-first Rad-Data MVP and Codex handoff"
```

Create the branch before copying if practical; adapt branch name if already present. Push only after review and authorization. Open the repo in Codex and paste the prompt in CODEX_HANDOFF.md. Use synthetic fixtures only. No new code, credentials, or live connections are supplied in this package.

