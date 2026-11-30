# OnlyCut — Release Asset Naming Policy v1.0 Adoption

- Status: Draft adoption; review and merge required
- Product: \`onlycut\`
- Policy: ONLYTOOLS Release Asset Naming Policy v1.0
- Effective scope: the first new Release created after this adoption is merged
- This document does not authorize a Tag, Release, upload, rebuild, signing operation, or publication.

## Adopted contract

OnlyCut explicitly adopts the canonical Windows x64 asset contract:

\`\`\`text
onlycut-setup-v<version>-windows-x64.msi
onlycut-checksums-v<version>-windows-x64.txt
onlycut-manifest-v<version>-windows-x64.json
\`\`\`

The legacy string \`release.assetNaming = "CutPic-Setup-x64.msi"\` remains in configuration for additive compatibility only. It does not override the structured v1.0 policy.

OnlyCut configures exactly one MSI setup payload, exactly one Manifest, and exactly one Checksums file whenever a payload exists. No EXE, portable package, symbols, or build-metadata asset is declared for this product.

## Existing v1.0.1 Draft boundary

The existing v1.0.1 Tag and Draft Release predate this policy adoption and are not modified by this PR.

- Do not rebuild, re-sign, rename, replace, re-upload, or otherwise alter the existing v1.0.1 MSI or its sidecars.
- Do not publish the existing v1.0.1 Draft Release under this new policy. Its asset names do not satisfy v1.0.
- The candidate workflow contains an explicit guard that refuses to rebuild version 1.0.1.
- The read-only Release Gate also rejects version 1.0.1.
- A future release requires a separately reviewed version change (currently \`Directory.Build.props\` remains 1.0.1), a new candidate run, canonical asset validation, and separate user authorization for any Tag or publication.

This is a freeze of the pre-adoption draft, not a retroactive renaming or a grandfather exception for a published Release.

## Candidate and release-gate workflow

The manual Windows candidate workflow will, only after an approved future version bump:

1. Build and independently inspect the MSI using the existing OnlyCut-specific checks.
2. Verify the original candidate manifest, MSI metadata, actual MSI database, ProductCode, UpgradeCode, x64 architecture, and SHA-256.
3. Copy the verified MSI bytes into a separate canonical asset directory without changing the original candidate files.
4. Generate the v1.0 Manifest and canonical Checksums file.
5. Run \`ods.py validate-assets\` against the exact three-file asset set.
6. Upload the canonical set only as a GitHub Actions workflow artifact; it does not create or update a GitHub Release.

The separate manual Release Gate downloads the canonical artifact from a successful candidate run on \`master\` for the exact same source commit. It validates configuration, README, source version, CHANGELOG, Release Notes, the complete asset directory, Manifest, Checksums, file sizes, and hashes. It has only \`actions: read\` and \`contents: read\` permissions and cannot publish.

## Safety

- Historical v1.0.0 and the pre-adoption v1.0.1 Draft Release remain unchanged.
- No product code, installer identity, UpgradeCode, install directory, user-data path, or MSI lifecycle behavior is changed.
- No Tag or Release is created, updated, or published.
- No candidate workflow is dispatched as part of this PR.
- The Windows build/test CI may validate application behavior, but it does not build or replace the frozen v1.0.1 MSI candidate.
