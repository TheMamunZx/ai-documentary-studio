# Contributing to AI Documentary Studio

Thanks for helping improve AI Documentary Studio. Because this repository ships a single discoverable agent skill plus stdlib-only helper scripts, small, well-tested changes are easiest to review and merge.

## Proposing Changes

- **Bug fixes & small improvements:** Open a pull request directly with a short description of what changed and why.
- **New features, pipeline changes, or template edits:** Open an issue first using the feature request template so we can agree on scope before you invest time.
- **Security issues:** Do not open a public issue. See [SECURITY.md](SECURITY.md).

## Repository Layout & Parity Rule

The canonical master skill lives at:

```text
.claude/skills/ai-documentary-studio/
```

Treat files inside `references/` as internal specialist playbooks—do **not** add extra `SKILL.md` files under this skill directory.

Whenever you edit anything under `.claude/skills/ai-documentary-studio/`, you **must** mirror the exact same change to:

```text
.agents/skills/ai-documentary-studio/
```

Both trees must remain 100% byte-for-byte identical (excluding `__pycache__/` and `*.pyc`). `scripts/validate_library.py` enforces this check and CI will fail if they drift.

## Local Checks Before Opening a PR

Run both commands from the repository root (on Windows, replace `python` with `py` if needed):

```bash
python scripts/validate_library.py
python -m unittest discover -s tests -v
```

What they verify:

- Required files, frontmatter, and reference links inside `SKILL.md`
- Exactly one discoverable `SKILL.md`
- Byte-for-byte parity between `.claude/skills/ai-documentary-studio/` and `.agents/skills/ai-documentary-studio/`
- Local relative links in `README.md` and `README_BN.md`
- Python syntax across all library and skill helper scripts
- Smoke tests for scaffolding, project validation, `check_env.py`, and `assemble_video.py`

## Pull Request Guidelines

- Keep PRs focused on one logical change.
- Preserve existing production templates and helper scripts unless the change explicitly targets them.
- Never commit `.env` files, API keys, tokens, credentials, or generated documentary outputs under `documentary-projects/`.
- Update `README.md`, `README_BN.md`, or `CHANGELOG.md` when user-facing behavior changes.
- Be accurate when documenting capabilities—do not claim media generation or MP4 rendering works unless you verified the output files.

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
