# Security Policy

## Reporting a Vulnerability

Please do **not** report security vulnerabilities, leaked credentials, or unsafe command-execution issues in a public GitHub issue.

Instead, report them privately through **GitHub Security Advisories**:

1. Open the repository's **Security** tab on GitHub.
2. Click **Report a vulnerability** (`https://github.com/TheMamunZx/ai-documentary-studio/security/advisories/new`).
3. Include a clear description, reproduction steps, affected file(s), and any suggested fix.

Expect an initial acknowledgement within a few days, followed by coordination on a fix and disclosure timeline.

## Credentials & Secrets

This project coordinates external AI media providers, TTS services, and FFmpeg locally. Contributors and users must follow these rules:

- Never commit `.env` files, API keys, OAuth tokens, provider cookies, or media credentials to Git.
- Use `.env.example` as a placeholder template only—keep real values in your local environment or `.env` (which is ignored by `.gitignore`).
- Never paste secrets into GitHub issues, pull requests, logs, manifests, prompts, or chat transcripts.
- If a key is accidentally committed, revoke and rotate it immediately with the provider before cleaning Git history.

## Supported Versions

Security fixes are applied to the latest commit on `main` and the latest tagged release (`1.0.x`).
