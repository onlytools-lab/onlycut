#!/usr/bin/env python3
"""ONLYTOOLS Standard utilities; Python standard library only."""
import argparse, datetime, hashlib, json, re, sys, os
import xml.etree.ElementTree as ET
from pathlib import Path

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-(?:alpha|beta|rc)\.(0|[1-9]\d*))?$")
PH = re.compile(r"\{\{[^}]+\}\}")

def read_json(path):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as e: raise ValueError(f"Cannot read JSON {path}: {e}")

def config(path, schema_path=None):
    """Validate product configuration exclusively against the canonical JSON Schema."""
    config_file = Path(path).resolve()
    if schema_path:
        schema_file = Path(schema_path).resolve()
    else:
        schema_file = Path(__file__).resolve().parent.parent / "schemas" / "onlytools-config.schema.json"
    if not schema_file.is_file():
        print(f"ERROR: canonical config schema not found: {schema_file}")
        print("Copy schemas/onlytools-config.schema.json alongside the ODS integration.")
        return 1
    try:
        import jsonschema
    except ImportError:
        print("ERROR: missing validation dependency 'jsonschema'. Install requirements-validation.txt.")
        return 1
    try:
        instance = read_json(config_file)
        schema = read_json(schema_file)
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(
            schema, format_checker=jsonschema.FormatChecker()
        )
        errors = sorted(
            validator.iter_errors(instance),
            key=lambda error: tuple(str(part) for part in error.absolute_path)
        )
    except (OSError, ValueError, TypeError) as e:
        print(f"ERROR: config/schema validation could not run: {e}")
        return 1
    if errors:
        for error in errors:
            location = ".".join(str(part) for part in error.absolute_path) or "<root>"
            print(f"ERROR: {location}: {error.message}")
        return 1
    product = instance.get("product", {})
    print(f"Config schema OK: {product.get('name')} ({product.get('slug')})")
    if "TODO" in json.dumps(instance, ensure_ascii=False):
        print("WARNING: TODO values remain; verify before release.")
    return 0

def readme(path):
    p=Path(path)
    if not p.exists(): print("ERROR: README missing"); return 1
    body=p.read_text(encoding="utf-8")
    required=["# ","## 功能特性","## 系统要求","## 下载与安装","## 快速开始","## 数据与隐私","## 问题反馈","## 许可证"]
    missing=[x for x in required if x not in body]
    placeholders=PH.findall(body)
    if missing or placeholders:
        if missing: print("ERROR: missing headings: "+", ".join(missing))
        if placeholders: print("ERROR: unresolved placeholders: "+", ".join(placeholders))
        return 1
    print("README structure OK; factual accuracy still requires review.")
    return 0

def release(notes,version,config_path="onlytools.config.json",manifest_path=None,tag=None,assets_dir=None):
    errors=[]
    c=read_json(config_path)
    product=c.get("product",{}).get("name","")
    policy=c.get("release",{}).get("assetNamingPolicy")
    version_valid = ASSET_SEMVER_RE.fullmatch(version) if policy is not None else SEMVER.fullmatch(version)
    if not version_valid: errors.append("invalid SemVer version")
    p=Path(notes)
    if not p.exists(): errors.append("Release Notes file missing")
    else:
        body=p.read_text(encoding="utf-8")
        for h in ("## Highlights","## Compatibility","## Downloads","## Verification"):
            if h not in body: errors.append("missing heading "+h)
        if PH.findall(body): errors.append("unresolved template placeholders")
        if "TODO" in body or "待补充" in body: errors.append("TODO remains")
        first = body.split("\n",1)[0].strip()
        expected = f"# {product} v{version}"
        if first != expected: errors.append(f"title must be '{expected}' (actual: '{first}')")
        m = re.search(r"(?ms)^## Downloads\s*(.*?)(?=^## |\Z)", body)
        listed = set(re.findall(r"\x60([^\x60]+)\x60", m.group(1))) if m else set()
        listed = {name for name in listed if re.search(r"\.(?:exe|msi|msix|zip|7z|html|txt|json)$", name, re.I)}
        if not listed: errors.append("Downloads section lists no assets")

        if policy is not None:
            if not tag or not assets_dir or not manifest_path:
                errors.append("adopted assetNamingPolicy requires --tag, --assets-dir, and --manifest")
            else:
                if validate_assets(version,tag,manifest_path,assets_dir,config_path) != 0:
                    errors.append("strict Release asset-set validation failed")
                else:
                    actual = {
                        item.name for item in Path(assets_dir).iterdir()
                        if item.is_file() and not item.is_symlink()
                    }
                    if listed != actual:
                        errors.append("Release Notes Downloads asset set does not exactly match validated asset directory")
        else:
            # Legacy mode remains compatible but is never described as policy-compliant.
            for asset_name in listed:
                embedded_versions = re.findall(r"v(\d+\.\d+\.\d+)", asset_name)
                if any(embedded != version for embedded in embedded_versions):
                    errors.append("asset name '{}' embeds a different version than v{}".format(asset_name, version))
            if manifest_path:
                try:
                    manifest = read_json(manifest_path)
                    if manifest.get("version") != version: errors.append("manifest version mismatch")
                    entries = manifest.get("assets")
                    if not isinstance(entries, list) or not entries: errors.append("manifest assets must be nonempty")
                    else:
                        names = [item.get("name") for item in entries if isinstance(item, dict)]
                        if len(names) != len(entries) or any(not isinstance(n, str) or not n or Path(n).name != n for n in names):
                            errors.append("manifest contains invalid asset names")
                        elif len(set(names)) != len(names):
                            errors.append("manifest contains duplicate asset names")
                        elif set(names) != listed:
                            errors.append("Downloads asset set does not exactly match manifest")
                        for item in entries:
                            if not isinstance(item, dict): continue
                            if type(item.get("size")) is not int or item["size"] <= 0: errors.append(f"invalid asset size: {item.get('name')}")
                            digest = item.get("sha256")
                            if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest): errors.append(f"invalid asset SHA-256: {item.get('name')}")
                except (OSError, ValueError, TypeError) as e:
                    errors.append(f"cannot validate release manifest: {e}")
    if errors:
        print("\n".join("ERROR: "+e for e in errors)); return 1
    mode = "STRICT_ASSET_POLICY" if policy is not None else "LEGACY_MODE; not asset-policy compliant"
    print(f"Release Notes and asset gate OK for v{version} ({mode})")
    return 0


ASSET_SEMVER_RE = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-((?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*))*))?$",
    re.ASCII
)
ASSET_PAYLOAD_TYPES = {"setup", "portable", "symbols", "build-metadata"}
ASSET_CONTROL_TYPES = {"manifest", "checksums"}
ASSET_TYPE_PATTERN = r"setup|portable|symbols|checksums|manifest|build-metadata"


def _sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_asset_filename(name, slug):
    pattern = (
        r"^" + re.escape(slug) +
        r"-(?P<type>" + ASSET_TYPE_PATTERN + r")"
        r"-v(?P<version>[^/]+)-windows-x64\.(?P<extension>[a-z0-9]+)$"
    )
    match = re.fullmatch(pattern, name, flags=re.ASCII)
    return match.groupdict() if match else None


def validate_assets(version, tag, manifest_path, assets_dir, config_path="onlytools.config.json"):
    """Read-only validation of an adopted Release Asset Naming Policy v1.0 asset set."""
    errors = []
    if not isinstance(version, str) or not ASSET_SEMVER_RE.fullmatch(version):
        errors.append("version must be complete SemVer 2.0.0 without build metadata")
    if tag != "v" + str(version):
        errors.append(f"tag must exactly equal v{version}")

    if config(config_path) != 0:
        print("ERROR: product configuration is not valid against the canonical Schema")
        return 1
    try:
        cfg = read_json(config_path)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot read product configuration: {exc}")
        return 1

    product = cfg.get("product", {})
    slug = product.get("slug")
    policy = cfg.get("release", {}).get("assetNamingPolicy")
    if not isinstance(policy, dict):
        print("ERROR: validate-assets requires explicit assetNamingPolicy adoption; legacy configurations remain LEGACY_MODE")
        return 1
    if "-" in str(version) and not policy.get("allowPrerelease", False):
        errors.append("pre-release version is not permitted by assetNamingPolicy.allowPrerelease")

    root = Path(assets_dir)
    try:
        root = root.resolve(strict=True)
    except OSError as exc:
        print(f"ERROR: assets directory cannot be resolved: {exc}")
        return 1
    if not root.is_dir():
        print("ERROR: assets path is not a directory")
        return 1

    inventory = {}
    try:
        for item in root.iterdir():
            if item.is_symlink() or not item.is_file():
                errors.append(f"asset directory contains a non-regular file: {item.name}")
                continue
            if item.name in inventory:
                errors.append(f"duplicate asset filename: {item.name}")
                continue
            inventory[item.name] = item
    except OSError as exc:
        print(f"ERROR: cannot enumerate assets directory: {exc}")
        return 1

    manifest_input = Path(manifest_path)
    if manifest_input.is_symlink():
        errors.append("manifest path must not be a symbolic link")
    manifest_file = manifest_input
    try:
        manifest_file = manifest_file.resolve(strict=True)
    except OSError as exc:
        print(f"ERROR: manifest file cannot be resolved: {exc}")
        return 1
    if manifest_file.parent != root or manifest_file.is_symlink() or not manifest_file.is_file():
        errors.append("manifest must be a regular file directly inside --assets-dir")
    if manifest_file.name not in inventory:
        errors.append("manifest file is not part of the actual asset inventory")

    manifest = None
    try:
        manifest = read_json(manifest_file)
    except (OSError, ValueError, TypeError) as exc:
        errors.append(f"cannot read release manifest: {exc}")

    if not isinstance(manifest, dict):
        errors.append("manifest root must be an object")
        manifest = {}
    if set(manifest) != {"schemaVersion", "version", "checksums", "assets"}:
        errors.append("manifest must contain exactly schemaVersion, version, checksums, and assets")
    if type(manifest.get("schemaVersion")) is not int or manifest.get("schemaVersion") != 1:
        errors.append("manifest schemaVersion must be integer 1")
    if manifest.get("version") != version:
        errors.append("manifest version mismatch")
    checksums_name = manifest.get("checksums")
    if not isinstance(checksums_name, str) or not checksums_name or Path(checksums_name).name != checksums_name:
        errors.append("manifest checksums must be a plain asset filename")
        checksums_name = ""

    entries = manifest.get("assets")
    if not isinstance(entries, list) or not entries:
        errors.append("manifest assets must be a nonempty array of payload entries")
        entries = []

    entry_names = []
    normalized_entries = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or set(entry) != {"name", "size", "sha256"}:
            errors.append(f"manifest assets[{index}] must contain exactly name, size, and sha256")
            continue
        name = entry.get("name")
        size = entry.get("size")
        digest = entry.get("sha256")
        if not isinstance(name, str) or not name or Path(name).name != name:
            errors.append(f"manifest assets[{index}] has an invalid filename")
            continue
        if name in entry_names:
            errors.append(f"manifest contains duplicate payload entry: {name}")
        entry_names.append(name)
        if type(size) is not int or size <= 0:
            errors.append(f"manifest has invalid byte size for {name}")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            errors.append(f"manifest has invalid lowercase SHA-256 for {name}")
        normalized_entries.append({"name": name, "size": size, "sha256": digest})

    schema_file = Path(__file__).resolve().parent.parent / "schemas" / "release-asset-manifest.schema.json"
    if schema_file.is_file():
        try:
            import jsonschema
            schema = read_json(schema_file)
            jsonschema.Draft202012Validator.check_schema(schema)
            schema_errors = sorted(
                jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).iter_errors(manifest),
                key=lambda error: tuple(str(part) for part in error.absolute_path)
            )
            for error in schema_errors:
                location = ".".join(str(part) for part in error.absolute_path) or "<root>"
                errors.append(f"manifest schema {location}: {error.message}")
        except (ImportError, OSError, ValueError, TypeError) as exc:
            errors.append(f"manifest Schema validation could not run: {exc}")
    else:
        errors.append(f"release asset manifest Schema missing: {schema_file}")

    parsed = {}
    grouped = {}
    for name, path in inventory.items():
        parts = _parse_asset_filename(name, slug)
        if not parts:
            errors.append(f"asset filename does not match canonical windows-x64 grammar: {name}")
            continue
        if parts["version"] != version:
            errors.append(f"asset filename version mismatch: {name}")
        artifact_type = parts["type"]
        extension = parts["extension"]
        parsed[name] = parts
        grouped.setdefault(artifact_type, []).append((name, extension, path))
        type_policy = policy.get("allowedTypes", {}).get(artifact_type)
        if not isinstance(type_policy, dict):
            errors.append(f"artifact type is not configured/allowed: {artifact_type} ({name})")
            continue
        if extension not in type_policy.get("extensions", []):
            errors.append(f"extension .{extension} is not allowed for {artifact_type}: {name}")

    allowed_types = policy.get("allowedTypes", {})
    for artifact_type, type_policy in allowed_types.items():
        assets = grouped.get(artifact_type, [])
        extensions = [item[1] for item in assets]
        if len(assets) > type_policy.get("maxCount", 0):
            errors.append(f"{artifact_type} asset count exceeds maxCount")
        allowed_sets = type_policy.get("allowedExtensionSets", [])
        if assets and not any(sorted(extensions) == sorted(ext_set) for ext_set in allowed_sets):
            errors.append(f"{artifact_type} actual extension set is not one of allowedExtensionSets")
        if type_policy.get("required") is True and not assets:
            errors.append(f"required artifact type is missing: {artifact_type}")

    payload_names = sorted(
        name for name, parts in parsed.items() if parts["type"] in ASSET_PAYLOAD_TYPES
    )
    if not payload_names:
        errors.append("release must contain at least one payload asset")
    if payload_names:
        for control_type in ("manifest", "checksums"):
            control_policy = allowed_types.get(control_type)
            if not isinstance(control_policy, dict) or control_policy.get("requiredWhenPayloadExists") is not True:
                errors.append(f"assetNamingPolicy must configure {control_type}.requiredWhenPayloadExists=true")
            if len(grouped.get(control_type, [])) != 1:
                errors.append(f"release with payload assets must contain exactly one {control_type} asset")

    manifest_parts = parsed.get(manifest_file.name)
    if manifest_parts and manifest_parts["type"] != "manifest":
        errors.append("--manifest filename must use artifact type 'manifest'")
    checksums_parts = parsed.get(checksums_name)
    if checksums_parts and checksums_parts["type"] != "checksums":
        errors.append("manifest checksums filename must use artifact type 'checksums'")
    if checksums_name and checksums_name not in inventory:
        errors.append(f"manifest checksums asset is missing: {checksums_name}")

    control_names = {manifest_file.name, checksums_name}
    if entry_names and any(name in control_names for name in entry_names):
        errors.append("manifest must not list itself or the checksums control asset")
    if set(entry_names) != set(payload_names):
        errors.append("manifest payload entries do not exactly match actual payload assets")
    expected_inventory = set(payload_names) | control_names
    if set(inventory) != expected_inventory:
        extra = sorted(set(inventory) - expected_inventory)
        missing = sorted(expected_inventory - set(inventory))
        if extra:
            errors.append("undeclared assets in directory: " + ", ".join(extra))
        if missing:
            errors.append("declared assets missing from directory: " + ", ".join(missing))

    for entry in normalized_entries:
        name = entry["name"]
        path = inventory.get(name)
        if path is None:
            errors.append(f"manifest payload file is missing: {name}")
            continue
        if type(entry["size"]) is int and entry["size"] > 0 and path.stat().st_size != entry["size"]:
            errors.append(f"manifest byte size mismatch: {name}")
        if isinstance(entry["sha256"], str) and re.fullmatch(r"[a-f0-9]{64}", entry["sha256"]):
            actual_digest = _sha256_file(path)
            if actual_digest != entry["sha256"]:
                errors.append(f"manifest SHA-256 mismatch: {name}")

    checksums_path = inventory.get(checksums_name)
    if checksums_path is not None and normalized_entries:
        expected_lines = "".join(
            f"{entry['sha256']}  {entry['name']}\n"
            for entry in sorted(normalized_entries, key=lambda item: item["name"])
        )
        try:
            actual_checksums = checksums_path.read_bytes().decode("utf-8")
            if actual_checksums != expected_lines:
                errors.append("Checksums content must be UTF-8, LF-terminated, sorted by filename, and exactly match Manifest payload hashes")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"cannot read Checksums file as UTF-8: {exc}")

    if errors:
        print("\n".join("ERROR: " + error for error in errors))
        return 1

    print(f"Release Asset Set OK: {len(inventory)} assets; version {version}; tag {tag}; policy v{policy['policyVersion']}")
    for name in sorted(inventory):
        print(f"ASSET SHA-256  {_sha256_file(inventory[name])}  {name}")
    return 0


def version_check(version, pkg_path="package.json", tauri_path="src-tauri/tauri.conf.json", *, config_path=None):
    """Check version sources while preserving the original Python API.

    Legacy callers may continue to pass pkg_path/tauri_path positionally or by
    keyword. New integrations pass config_path=... to use build.versionFiles
    from onlytools.config.json; the two calling conventions remain unambiguous.
    """
    if not SEMVER.fullmatch(version):
        print("ERROR: invalid SemVer version"); return 1
    try:
        try:
            from .check_product_version import check
        except ImportError:
            from check_product_version import check
        if config_path is None:
            files = [pkg_path, tauri_path]
            check(version, files, base_dir=None, allow_absolute=True)
        else:
            config_file = Path(config_path).resolve()
            cfg = read_json(config_file)
            files = cfg.get("build", {}).get("versionFiles")
            if files is None:
                files = ["package.json", "src-tauri/tauri.conf.json"]
            root = config_file.parent.resolve()
            for name in files:
                candidate = Path(name)
                if candidate.is_absolute() or ".." in candidate.parts:
                    raise ValueError(f"Invalid version source path: {name}")
                source = (root / candidate).resolve()
                if not source.is_relative_to(root) or not source.is_file():
                    raise ValueError(f"Invalid or missing version source: {name}")
                if source.suffix == ".json":
                    data = read_json(source)
                    actual = data.get("version") or data.get("package", {}).get("version")
                elif source.suffix in (".csproj", ".props"):
                    document = ET.parse(source).getroot()
                    actual = document.findtext(".//Version") or document.findtext(".//VersionPrefix")
                else:
                    raise ValueError(f"Unsupported version source: {name}")
                if actual != version:
                    raise ValueError(f"{name}: expected {version}, got {actual}")
    except (OSError, ValueError, TypeError, ET.ParseError) as e:
        print("ERROR:", e); return 1
    print(f"Version sources agree: {version} ({len(files)} declared source(s))")
    return 0

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CATEGORIES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")

def changelog_check(path, version, config_path="onlytools.config.json", structure_only=False):
    """CHANGELOG 校验：
    structure_only（PR 用）：只看结构（有 Unreleased、章节格式良好、无占位符）
    完整模式（发布用）：目标版本章节存在 + 真实日历日期 + 至少一个分类有实际条目 +
    精确链接定义 [x.y.z]: <repo>/releases/tag/vx.y.z + [Unreleased] 比较链接指向当前版本
    """
    errors=[]
    p=Path(path)
    if not p.exists(): print("ERROR: CHANGELOG missing"); return 1
    body=p.read_text(encoding="utf-8")
    c=read_json(config_path); repo=c.get("repository",{}).get("url","").rstrip("/")

    if not re.search(r"(?m)^## \[Unreleased\]", body): errors.append("missing [Unreleased] section")
    if PH.findall(body): errors.append("unresolved template placeholders")
    bad = re.findall(r"(?m)^## \[(?!Unreleased\])([^\]]+)\](?: - (\S+))?", body)
    for name, date in bad:
        if not SEMVER.fullmatch(name): errors.append(f"malformed version heading [{name}]")
        if date and not DATE_RE.fullmatch(date):
            errors.append(f"[{name}] date '{date}' not YYYY-MM-DD")
        elif date:
            try: datetime.date.fromisoformat(date)
            except ValueError: errors.append(f"[{name}] date '{date}' is not a real calendar date")

    if not structure_only:
        m=re.search(rf"(?ms)^## \[{re.escape(version)}\](?: - (\S+))?\s*(.*?)(?=^## \[|\Z)",body)
        if not m:
            errors.append(f"CHANGELOG section [{version}] not found")
        else:
            date, content = m.group(1), m.group(2)
            if not date or not DATE_RE.fullmatch(date):
                errors.append(f"[{version}] section has no valid date (YYYY-MM-DD)")
            else:
                try: datetime.date.fromisoformat(date)
                except ValueError: errors.append(f"[{version}] date '{date}' is not a real calendar date")
            # 分类下必须有实际条目（### 行后至少一条 - 列表项）
            has_entry = False
            for cat in CATEGORIES:
                cm = re.search(rf"(?ms)^### {cat}\s*\n((?:^[ \t]*[-*].*\n?)+)", content)
                if cm: has_entry = True
            if not has_entry: errors.append(f"[{version}] section has no non-empty categorized entries")
        if repo:
            # 精确匹配链接定义行（防止只在正文出现字符串蒙混）
            if not re.search(rf"(?m)^\[{re.escape(version)}\]: {re.escape(repo)}/releases/tag/v{re.escape(version)}$", body):
                errors.append(f"link definition [{version}]: {repo}/releases/tag/v{version} missing")
            if not re.search(rf"(?m)^\[Unreleased\]: {re.escape(repo)}/compare/v{re.escape(version)}\.\.\.HEAD$", body):
                errors.append(f"link definition [Unreleased]: {repo}/compare/v{version}...HEAD missing")
    if errors:
        print("\n".join("ERROR: "+e for e in errors)); return 1
    print(f"CHANGELOG OK" + ("" if structure_only else f" for v{version}"))
    return 0

def hashes(paths):
    failed=False
    for item in paths:
        p=Path(item)
        if not p.is_file(): print("ERROR: missing file "+str(p)); failed=True; continue
        h=hashlib.sha256()
        with p.open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
        print(f"{h.hexdigest()}  {p}")
    return int(failed)

def draft(cfgpath,changelog,version,out):
    c=read_json(cfgpath); name=c.get("product",{}).get("name","TODO")
    text=Path(changelog).read_text(encoding="utf-8")
    m=re.search(rf"(?ms)^## \[{re.escape(version)}\](?: - .*?)?\s*(.*?)(?=^## \[|\Z)",text)
    if not m: print(f"ERROR: CHANGELOG section [{version}] not found"); return 1
    body=f"""# {name} v{version}

## Highlights
TODO: Summarize user value from verified changes.

{m.group(1).strip()}

## Compatibility
- Windows: TODO
- Architecture: TODO
- Runtime: TODO
- Breaking changes / migration: TODO

## Known Issues
TODO: Record verified issues or state none within the tested scope.

## Downloads
TODO: Add actual assets and SHA-256.

## Verification
- Build: TODO
- Tests: TODO
- Package smoke test: TODO
"""
    Path(out).write_text(body,encoding="utf-8")
    print(f"Draft created: {out}. Complete all TODOs before release.")
    return 0

def main():
    p=argparse.ArgumentParser(prog="ods"); s=p.add_subparsers(dest="cmd",required=True)
    x=s.add_parser("validate-config"); x.add_argument("--config",required=True); x.add_argument("--schema",default=None)
    x=s.add_parser("validate-readme"); x.add_argument("--readme",default="README.md")
    x=s.add_parser("validate-release"); x.add_argument("--notes",required=True); x.add_argument("--version",required=True); x.add_argument("--manifest",default=None); x.add_argument("--tag",default=None); x.add_argument("--assets-dir",default=None); x.add_argument("--config",default="onlytools.config.json")
    x=s.add_parser("validate-assets"); x.add_argument("--version",required=True); x.add_argument("--tag",required=True); x.add_argument("--manifest",required=True); x.add_argument("--assets-dir",required=True); x.add_argument("--config",default="onlytools.config.json")
    x=s.add_parser("validate-version"); x.add_argument("--version",required=True); x.add_argument("--config",default="onlytools.config.json")
    x=s.add_parser("validate-changelog"); x.add_argument("--changelog",default="CHANGELOG.md"); x.add_argument("--version",default=""); x.add_argument("--structure-only",action="store_true")
    x=s.add_parser("hash-artifacts"); x.add_argument("artifacts",nargs="+")
    x=s.add_parser("release-notes"); x.add_argument("--config",default="onlytools.config.json"); x.add_argument("--changelog",default="CHANGELOG.md"); x.add_argument("--version",required=True); x.add_argument("--output",default="RELEASE_NOTES.md")
    a=p.parse_args()
    try:
        if a.cmd=="validate-config": return config(a.config,a.schema)
        if a.cmd=="validate-readme": return readme(a.readme)
        if a.cmd=="validate-release": return release(a.notes,a.version,a.config,a.manifest,a.tag,a.assets_dir)
        if a.cmd=="validate-assets": return validate_assets(a.version,a.tag,a.manifest,a.assets_dir,a.config)
        if a.cmd=="validate-version": return version_check(a.version, config_path=a.config)
        if a.cmd=="validate-changelog": return changelog_check(a.changelog,a.version,structure_only=a.structure_only)
        if a.cmd=="hash-artifacts": return hashes(a.artifacts)
        if a.cmd=="release-notes": return draft(a.config,a.changelog,a.version,a.output)
    except Exception as e: print("ERROR:",e); return 1
    return 2
if __name__=="__main__": sys.exit(main())
