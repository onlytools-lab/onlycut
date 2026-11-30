# ONLYTOOLS AI Engineering Instructions

This is the canonical instruction file. Read it, `onlytools.config.json`, and `skills/onlytools-product-engineering/SKILL.md` before making changes. The Skill operationalizes the workflow; this file remains authoritative if wording differs.

## Before work
1. Inspect README, CHANGELOG, config, source, build scripts, tests, current version and latest tag.
2. Establish what is implemented, experimental, planned, or unknown.
3. Give a concise plan before broad changes.
4. Ask before destructive changes, data migration, security-sensitive changes, or public release.

## Truth and evidence
- Describe only behavior supported by code or verified documentation.
- Never invent features, Windows compatibility, architectures, performance figures, privacy claims, downloads, test results, sizes, or hashes.
- Mark unknown facts `TODO` / `待确认`.
- Report commands actually run and their real outcomes. Never claim skipped tests passed.
- Do not silently change licenses, data formats, network behavior, update mechanisms, or security posture.

## Engineering
Inspect the existing architecture, make scoped changes, add/update tests, run relevant tests/lint/type checks/builds, and update user documentation when behavior changes. Avoid unrelated refactors and unnecessary dependencies.

## README
Normally include: product identity, overview, verified features, real screenshots, verified Windows requirements, installation, quick start, data/privacy/network behavior, downloads, FAQ, support, license, and legacy-name history where applicable.

## CHANGELOG
Follow Keep a Changelog categories: Added, Changed, Deprecated, Removed, Fixed, Security. Keep newest first and include Unreleased.

## Release
- Use SemVer; stable tag `vMAJOR.MINOR.PATCH`.
- Release title: `<ProductName> vX.Y.Z`.
- Explain user-visible changes, compatibility, breaking changes/migration, known issues, exact assets, and verification.
- Build assets must be real outputs. Calculate SHA-256 from actual files.
- Preserve old tags and historical Release assets.
- Verify Windows versions, architectures, runtime dependencies, installer/portable behavior, elevation, upgrade, and uninstall rather than assuming.

## Authorization
AI may prepare code, docs, builds, and draft notes. Do not publish a public Release, push a release tag, overwrite assets, or deploy production without explicit user approval.

## Cross-stack verification
Use `build.commands` and `build.versionFiles` as discovery hints, then inspect the actual manifests and scripts before executing them. For Tauri, inspect npm scripts, lockfile, TypeScript tests, Rust toolchain, and Tauri bundling. For .NET/WPF/WiX, inspect SDK pinning, solution/projects, target framework, runtime identifiers, WiX configuration, and test projects. Linux CI is not evidence of Windows installer, GUI, upgrade, or uninstall behavior. Mark unsupported or unexecuted checks NOT TESTED.

## Governance baseline
Prefer simple, stable Level-1 controls. Do not introduce cryptographic provenance machinery without separate approval. Work on isolated branches and Draft PRs where requested. Never merge, mark ready, create tags, publish releases, overwrite assets, or deploy without explicit authorization.

## Completion report
Report completed work, changed files, exact commands/results, skipped checks, risks, and (for release tasks) proposed version/tag/title/assets/hashes/remaining approvals.
