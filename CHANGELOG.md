# Changelog

## 1.0.0

- Unified the library under one discoverable `ai-documentary-studio` master skill with 18 internal reference modules (`references/00-production-control.md` through `17-voice-generation.md` plus `INDEX.md`).
- Documented the 12-stage production pipeline and 3-gate Checkpoint Contract (Brief/Plan confirmation, Paid API/media cost gate, and Final export/upload approval).
- Enforced 100% byte-for-byte parity between canonical `.claude/skills/ai-documentary-studio/` and `.agents/skills/ai-documentary-studio/` in `scripts/validate_library.py`.
- Added stdlib-only helper scripts: `new_project.py`, `validate_project.py`, `check_env.py`, and `assemble_video.py`, plus `.env.example` for safe environment configuration.
- Added automated smoke tests (`tests/test_smoke.py`) and GitHub Actions CI (`.github/workflows/ci.yml`), with `validate_library.py` checking syntax for all helper scripts and local relative links in both `README.md` and `README_BN.md`.
- Added a verified 30-second Hindi sample documentary project (`examples/sample-30s-documentary/`) and animated preview GIF (`docs/sample-preview.gif`).
- Added optional `--target claude|agents|all` / `-Target claude|agents|all` support to the global installer scripts (`install-global-unix.sh` and `install-global-windows.ps1`).
- Added community health files (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, issue templates, and pull request template) and switched README CI badges to live GitHub Actions status.
