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

def release(notes,version,config_path="onlytools.config.json",manifest_path=None):
    errors=[]
    if not SEMVER.fullmatch(version): errors.append("invalid SemVer version")
    c=read_json(config_path); product=c.get("product",{}).get("name","")
    p=Path(notes)
    if not p.exists(): errors.append("Release Notes file missing")
    else:
        body=p.read_text(encoding="utf-8")
        for h in ("## Highlights","## Compatibility","## Downloads","## Verification"):
            if h not in body: errors.append("missing heading "+h)
        if PH.findall(body): errors.append("unresolved template placeholders")
        if "TODO" in body or "待补充" in body: errors.append("TODO remains")
        # 标题必须精确为「# 产品名 vX.Y.Z」（防旧文件改名复用）
        first = body.split("\n",1)[0].strip()
        expected = f"# {product} v{version}"
        if first != expected: errors.append(f"title must be '{expected}' (actual: '{first}')")
        # Asset identity is declared by the release manifest, never inferred from filenames.
        m = re.search(r"(?ms)^## Downloads\s*(.*?)(?=^## |\Z)", body)
        listed = set(re.findall(r"\x60([^\x60]+)\x60", m.group(1))) if m else set()
        listed = {name for name in listed if re.search(r"\.(?:exe|msi|msix|zip|7z|html|txt|json)$", name, re.I)}
        if not listed: errors.append("Downloads section lists no assets")
        # Versioned filenames must match the target release; unversioned legacy names remain valid.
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
    print(f"Release Notes structure OK for v{version}")
    return 0

def version_check(version, config_path="onlytools.config.json", legacy_tauri_path=None):
    """Check all declared product version sources; retain legacy Tauri fallback."""
    if not SEMVER.fullmatch(version):
        print("ERROR: invalid SemVer version"); return 1
    try:
        try:
            from .check_product_version import check
        except ImportError:
            from check_product_version import check
        if legacy_tauri_path is not None:
            # Backward-compatible Python API: historically accepted explicit absolute paths.
            for source in (config_path, legacy_tauri_path):
                path = Path(source)
                if path.suffix == ".json":
                    data = read_json(path)
                    actual = data.get("version") or data.get("package", {}).get("version")
                elif path.suffix in (".csproj", ".props"):
                    root = ET.parse(path).getroot()
                    actual = root.findtext(".//Version") or root.findtext(".//VersionPrefix")
                else:
                    raise ValueError(f"Unsupported version source: {source}")
                if actual != version:
                    raise ValueError(f"{source}: expected {version}, got {actual}")
            files = [config_path, legacy_tauri_path]
        else:
            config_file = Path(config_path).resolve()
            cfg = read_json(config_file)
            files = cfg.get("build", {}).get("versionFiles")
            if files is None:
                files = ["package.json", "src-tauri/tauri.conf.json"]
            previous = Path.cwd()
            try:
                os.chdir(config_file.parent)
                check(version, files)
            finally:
                os.chdir(previous)
    except (OSError, ValueError, TypeError) as e:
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
    x=s.add_parser("validate-release"); x.add_argument("--notes",required=True); x.add_argument("--version",required=True); x.add_argument("--manifest",default=None); x.add_argument("--config",default="onlytools.config.json")
    x=s.add_parser("validate-version"); x.add_argument("--version",required=True); x.add_argument("--config",default="onlytools.config.json")
    x=s.add_parser("validate-changelog"); x.add_argument("--changelog",default="CHANGELOG.md"); x.add_argument("--version",default=""); x.add_argument("--structure-only",action="store_true")
    x=s.add_parser("hash-artifacts"); x.add_argument("artifacts",nargs="+")
    x=s.add_parser("release-notes"); x.add_argument("--config",default="onlytools.config.json"); x.add_argument("--changelog",default="CHANGELOG.md"); x.add_argument("--version",required=True); x.add_argument("--output",default="RELEASE_NOTES.md")
    a=p.parse_args()
    try:
        if a.cmd=="validate-config": return config(a.config,a.schema)
        if a.cmd=="validate-readme": return readme(a.readme)
        if a.cmd=="validate-release": return release(a.notes,a.version,a.config,a.manifest)
        if a.cmd=="validate-version": return version_check(a.version,a.config)
        if a.cmd=="validate-changelog": return changelog_check(a.changelog,a.version,structure_only=a.structure_only)
        if a.cmd=="hash-artifacts": return hashes(a.artifacts)
        if a.cmd=="release-notes": return draft(a.config,a.changelog,a.version,a.output)
    except Exception as e: print("ERROR:",e); return 1
    return 2
if __name__=="__main__": sys.exit(main())
