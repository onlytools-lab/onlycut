---
name: onlytools-product-engineering
description: Apply ONLYTOOLS engineering, documentation, testing, Windows packaging, versioning, changelog, GitHub Release, and quality standards. Use for feature development, repository audits, README/CHANGELOG work, release preparation, packaging, and cross-stack validation.
---

# ONLYTOOLS Product Engineering Skill

This Skill operationalizes the repository-root `AGENTS.md` and product `onlytools.config.json`. If this Skill conflicts with `AGENTS.md`, follow `AGENTS.md`; if product facts conflict with a template or assumption, trust inspected source and verified test evidence. Never invent missing facts.

## 1. Mandatory context discovery

Before changing files:

1. Read `AGENTS.md`, `onlytools.config.json`, README, CHANGELOG, and this Skill.
2. Inspect repository status, recent commits, current version/tag, workflows, build scripts, tests, dependency manifests, and relevant source.
3. Identify the actual application stack and packaging path; do not infer it from product name.
4. Separate verified behavior, implementation evidence, documented claims, planned work, and unknowns.
5. For broad work, state a concise plan, scope, risks, and tests before editing.
6. Preserve existing product-specific workflows, signing, update, installer, data, and compatibility behavior. Extend or merge; never replace blindly.

If a required source, test environment, credential, Windows runner, or product artifact is unavailable, mark the check NOT RUN / NOT TESTED and explain why.

## 2. Change execution

- Make the smallest coherent change on an isolated branch.
- Add regression coverage for changed behavior and negative cases for important validation rules.
- Keep dependencies justified and pinned or bounded through the repository's declared dependency policy.
- Run focused tests first, then the repository's declared verification command, lint/type checks, and build where feasible.
- Update README, CHANGELOG, configuration, and release documentation only when the user-visible or operational behavior changes.
- Never modify unrelated products or shared release assets as incidental cleanup.

## 3. Documentation truth

### README
Use `templates/README.template.md` where applicable. Base feature, platform, architecture, runtime, permissions, privacy, network, and download statements on source or executed tests. Screenshots must be real product captures. Do not fabricate badges, URLs, or compatibility claims.

### CHANGELOG
Use Keep a Changelog categories (Added, Changed, Deprecated, Removed, Fixed, Security). Keep `Unreleased` first; describe user-visible effects rather than copying commit history. Do not backfill speculative entries.

### AI handoff
A handoff must include repository and branch, exact base/head commit, task scope, changed paths, commands actually executed, pass/fail/not-run results, known limitations, and the next authorized action. Do not state that another AI has executed work unless evidence exists.

## 4. Cross-stack validation

Read `build.commands`, `build.versionFiles`, and repository scripts before choosing commands. The config is descriptive; verify that each command exists before running it.

- **Tauri / web frontend:** inspect package scripts, lockfile, TypeScript/lint/test configuration, Rust toolchain and Tauri bundle settings. Use the repository's own verify/test/build scripts; do not assume npm script names or that Linux builds validate Windows installers.
- **.NET / WPF / WiX:** inspect global.json, solution/project files, TargetFramework, RuntimeIdentifier, WiX project, signing settings, and test projects. Run declared dotnet restore/build/test commands where the runner supports them. Linux compilation is not proof of Windows installation, upgrade, GUI, or uninstall behavior.
- **Other stacks:** follow the actual manifests and project-owned workflows. Do not force a Tauri or .NET convention onto another product.

For Windows desktop products, distinguish automated unit/build checks from Windows runtime evidence. Verify (or explicitly mark untested): supported Windows versions, x64/ARM64, runtime dependencies, elevation, install/repair/upgrade, uninstall, retained user data, and clean-machine launch.

## 5. Release readiness (preparation is not authorization)

1. Inspect current version sources, tags, CHANGELOG, release history, build workflows, and blockers.
2. Recommend SemVer with evidence and explain compatibility implications.
3. Align every declared version source; preserve existing product-specific version conventions.
4. Validate Release Notes, exact asset inventory, size, architecture, and SHA-256 from actual final bytes.
5. Run the read-only preflight and evidence validators where available.
6. Present a release checklist with passed, failed, and untested items.

Never create or push a formal tag, publish a Release, overwrite an asset, sign with an unapproved key, upload to mirrors, or deploy production unless the user explicitly authorizes that exact action. A green CI run is not release approval.

## 6. ONLYTOOLS governance and review boundaries

- Prefer simple, stable Level-1 controls; do not introduce cryptographic provenance or complex supply-chain machinery unless separately approved.
- Keep changes on an independent branch and submit a Draft PR for review when that is the agreed workflow.
- Do not merge, mark ready, tag, publish, or deploy without explicit authorization.
- Preserve historical tags and release assets.
- CI is evidence for the checks it actually ran, not proof of untested Windows behavior or factual correctness.

## 7. Completion report

Report:
- objective and scope;
- branch, base/head SHA, PR link and Draft status;
- changed files and rationale;
- exact commands and test counts/results;
- checks not run and why;
- residual risks and compatibility notes;
- next proposed step and any approval required.

Never collapse PASS, FAIL, and NOT TESTED into a single “green” status.
