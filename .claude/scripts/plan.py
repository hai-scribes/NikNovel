#!/usr/bin/env python3
"""
plan.py — Product index manager for the AI development pipeline.

Manages .specs/product.yaml (feature/spec index) and syncs status with
full spec files in .specs/features/ and .specs/registry.yaml.

Usage:
  plan.py status                              Overview + planned specs
  plan.py next                                Next spec (respects dependencies)
  plan.py feature <id>                        One feature's index data
  plan.py spec-summary <id>                   Compact summary from full spec file
  plan.py add-feature --name X [--deps Y] [--creates Z] [--requires W]
  plan.py add-spec --feature N --title X      Add spec index entry to feature
  plan.py start-spec <id>                     Status -> in-progress (both files)
  plan.py complete-spec <id>                  Status -> done (product.yaml + spec + registry)
  plan.py update-description --feature N --desc X
  plan.py cut-feature <id>                    Remove from index, output cleanup plan
  plan.py cut-spec <id>                       Remove spec from feature's index
  plan.py registry-sync                       Rebuild registry from all spec files
  plan.py registry-check <spec-id>            Entity conflicts + dependency check
  plan.py related-tests <feature-id>          Related features + their test names (T2)
  plan.py coverage-report                     AC coverage by regression scenarios
"""

import argparse
import glob as globmod
import os
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERROR: pyyaml not installed. Run: pip3 install pyyaml", file=sys.stderr)
    sys.exit(1)


SPECS_DIR = Path(".specs")
PRODUCT_FILE = SPECS_DIR / "product.yaml"
FEATURES_DIR = SPECS_DIR / "features"
REGISTRY_FILE = SPECS_DIR / "registry.yaml"
REGRESSION_FILE = SPECS_DIR / "regression-scenarios.yaml"


def load_yaml(path):
    """Load a YAML file, return None if missing."""
    if not path.exists():
        return None
    with open(path) as f:
        return yaml.safe_load(f) or {}


def save_yaml(path, data):
    """Write YAML with consistent formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False, allow_unicode=True, width=120)


def load_product():
    """Load product.yaml or exit with error."""
    data = load_yaml(PRODUCT_FILE)
    if data is None:
        print("ERROR: .specs/product.yaml not found. Run /product to create a plan.", file=sys.stderr)
        sys.exit(1)
    # Ensure defaults
    data.setdefault("features", [])
    data.setdefault("next_feature_id", 1)
    data.setdefault("next_spec_id", 1)
    return data


def find_feature(product, feature_id):
    """Find a feature by ID."""
    for f in product.get("features", []):
        if f["id"] == feature_id:
            return f
    return None


def find_spec_in_product(product, spec_id):
    """Find a spec entry across all features, return (feature, spec)."""
    for f in product.get("features", []):
        for s in f.get("specs", []):
            if s["id"] == spec_id:
                return f, s
    return None, None


def find_spec_file(spec_entry):
    """Find the full spec file on disk for a spec index entry."""
    slug = spec_entry.get("slug", "")
    path = FEATURES_DIR / f"{slug}.yaml"
    if path.exists():
        return path
    # Try glob match
    matches = list(FEATURES_DIR.glob(f"*{slug}*.yaml"))
    return matches[0] if matches else None


def load_spec_file(spec_entry):
    """Load the full spec YAML for a spec index entry."""
    path = find_spec_file(spec_entry)
    if path is None:
        return None, None
    return load_yaml(path), path


def all_spec_files():
    """Yield (path, data) for every spec file in .specs/features/."""
    if not FEATURES_DIR.exists():
        return
    for p in sorted(FEATURES_DIR.glob("*.yaml")):
        data = load_yaml(p)
        if data:
            yield p, data


# ─── Commands ────────────────────────────────────────────────────────────────


def cmd_status(_args):
    """Show features overview + planned specs."""
    product = load_product()
    name = product.get("name", "Unnamed")
    features = product.get("features", [])

    total = len(features)
    done = sum(1 for f in features if f.get("status") == "done")

    print(f"Product: {name}")
    print(f"Progress: {done}/{total} features done")
    if product.get("architecture"):
        arch = product["architecture"]
        if arch.get("stack"):
            print(f"Stack: {', '.join(arch['stack'])}")
    print()

    # Feature table
    print(f"{'ID':<4} {'Feature':<30} {'Status':<14} {'Specs':<6} {'Dependencies'}")
    print("-" * 80)
    for f in features:
        specs = f.get("specs", [])
        spec_count = len(specs)
        spec_done = sum(1 for s in specs if s.get("status") == "done")
        deps = ", ".join(str(d) for d in f.get("dependencies", []))
        status = f.get("status", "planned")
        print(f"{f['id']:<4} {f['name']:<30} {status:<14} {spec_done}/{spec_count:<4} {deps or '-'}")

    # Planned specs
    planned = []
    for f in features:
        for s in f.get("specs", []):
            if s.get("status") in ("planned", "in-progress"):
                planned.append((f, s))

    if planned:
        print(f"\nPending specs:")
        for f, s in planned:
            marker = "*" if s.get("status") == "in-progress" else " "
            print(f"  {marker} Spec {s['id']:>3}: {s.get('title', s.get('slug', '?')):<40} (Feature {f['id']}: {f['name']}) [{s.get('status')}]")


def cmd_next(_args):
    """Show next spec to work on (respects dependencies)."""
    product = load_product()
    features = product.get("features", [])

    # Build set of done feature IDs
    done_features = {f["id"] for f in features if f.get("status") == "done"}

    # Find in-progress specs first
    for f in features:
        for s in f.get("specs", []):
            if s.get("status") == "in-progress":
                print(f"In progress: Spec {s['id']} — {s.get('title', s.get('slug', '?'))}")
                print(f"  Feature {f['id']}: {f['name']}")
                slug = s.get("slug", "")
                print(f"  File: .specs/features/{slug}.yaml")
                return

    # Find next planned spec whose feature dependencies are met
    for f in features:
        if f.get("status") in ("done", "cut", "deferred"):
            continue
        deps = f.get("dependencies", [])
        if all(d in done_features for d in deps):
            for s in f.get("specs", []):
                if s.get("status") == "planned":
                    print(f"Next: Spec {s['id']} — {s.get('title', s.get('slug', '?'))}")
                    print(f"  Feature {f['id']}: {f['name']}")
                    slug = s.get("slug", "")
                    print(f"  File: .specs/features/{slug}.yaml")
                    return

    print("No pending specs found. All work complete or blocked by dependencies.")


def cmd_feature(args):
    """Show one feature's index data."""
    product = load_product()
    f = find_feature(product, args.id)
    if not f:
        print(f"ERROR: Feature {args.id} not found.", file=sys.stderr)
        sys.exit(1)

    print(f"Feature {f['id']}: {f['name']}")
    print(f"  Status: {f.get('status', 'planned')}")
    print(f"  Description: {f.get('description', '-')}")
    deps = f.get("dependencies", [])
    print(f"  Dependencies: {', '.join(str(d) for d in deps) if deps else '-'}")
    entities = f.get("entities", {})
    if entities.get("creates"):
        print(f"  Creates: {', '.join(entities['creates'])}")
    if entities.get("requires"):
        print(f"  Requires: {', '.join(entities['requires'])}")

    specs = f.get("specs", [])
    if specs:
        print(f"  Specs ({len(specs)}):")
        for s in specs:
            file_exists = find_spec_file(s) is not None
            marker = "Y" if file_exists else "N"
            print(f"    [{marker}] Spec {s['id']}: {s.get('title', s.get('slug', '?'))} [{s.get('status', '?')}]")


def cmd_spec_summary(args):
    """Compact summary from full spec file."""
    product = load_product()
    feature, spec_entry = find_spec_in_product(product, args.id)
    if not spec_entry:
        print(f"ERROR: Spec {args.id} not found in product.yaml.", file=sys.stderr)
        sys.exit(1)

    spec_data, spec_path = load_spec_file(spec_entry)
    if spec_data is None:
        print(f"Spec {args.id}: {spec_entry.get('title', '?')} (Feature {feature['id']}: {feature['name']}) [planned, not yet created]")
        return

    # Build summary
    status = spec_data.get("status", "?")
    print(f"Spec {args.id}: {spec_entry.get('slug', '?')} (Feature {feature['id']}: {feature['name']}) [{status}]")

    problem = spec_data.get("problem", "")
    if problem:
        # Truncate long problems
        problem_str = str(problem).strip()
        if len(problem_str) > 200:
            problem_str = problem_str[:197] + "..."
        print(f"Problem: {problem_str}")

    acs = spec_data.get("acceptance_criteria", [])
    if acs:
        progress = spec_data.get("progress", {})
        ac_parts = []
        for ac in acs:
            ac_id = ac.get("id", "?")
            ac_title = ac.get("title", "?")
            ac_status = progress.get(ac_id, "pending")
            ac_parts.append(f"{ac_id} {ac_title} [{ac_status}]")
        print(f"ACs: {', '.join(ac_parts)}")
        done_count = sum(1 for ac in acs if progress.get(ac.get("id", ""), "") == "done")
        print(f"Progress: {done_count}/{len(acs)} ACs done")

    entities = spec_data.get("entities", {})
    parts = []
    if entities.get("creates"):
        if isinstance(entities["creates"], dict):
            parts.append(f"creates [{', '.join(entities['creates'].keys())}]")
        elif isinstance(entities["creates"], list):
            parts.append(f"creates [{', '.join(str(e) for e in entities['creates'])}]")
    if entities.get("requires"):
        parts.append(f"requires [{', '.join(str(e) for e in entities['requires'])}]")
    if parts:
        print(f"Entities: {', '.join(parts)}")

    contracts = spec_data.get("contracts", {})
    if contracts.get("api"):
        endpoints = list(contracts["api"].keys())
        print(f"Contracts: {', '.join(endpoints)}")

    print(f"File: {spec_path}")


def cmd_add_feature(args):
    """Add a new feature to the index."""
    product = load_product()
    fid = product["next_feature_id"]
    product["next_feature_id"] = fid + 1

    feature = {
        "id": fid,
        "name": args.name,
        "description": "",
        "status": "planned",
        "dependencies": [],
        "entities": {},
        "specs": [],
    }

    if args.deps:
        feature["dependencies"] = [int(d.strip()) for d in args.deps.split(",")]
    if args.creates:
        feature["entities"]["creates"] = [c.strip() for c in args.creates.split(",")]
    if args.requires:
        feature["entities"]["requires"] = [r.strip() for r in args.requires.split(",")]

    product["features"].append(feature)
    save_yaml(PRODUCT_FILE, product)
    print(f"Added Feature {fid}: {args.name}")


def cmd_add_spec(args):
    """Add a spec index entry to a feature."""
    product = load_product()
    feature = find_feature(product, args.feature)
    if not feature:
        print(f"ERROR: Feature {args.feature} not found.", file=sys.stderr)
        sys.exit(1)

    sid = product["next_spec_id"]
    product["next_spec_id"] = sid + 1

    # Generate slug: NNN-kebab-title
    slug_base = args.title.lower().replace(" ", "-").replace("_", "-")
    # Remove non-alphanumeric except hyphens
    slug_base = "".join(c for c in slug_base if c.isalnum() or c == "-")
    slug_base = slug_base.strip("-")
    slug = f"{sid:03d}-{slug_base}"

    spec_entry = {
        "id": sid,
        "slug": slug,
        "title": args.title,
        "status": "planned",
    }

    feature.setdefault("specs", []).append(spec_entry)
    _update_feature_status(product, feature)
    save_yaml(PRODUCT_FILE, product)
    print(f"Added Spec {sid}: {args.title} (slug: {slug}) to Feature {feature['id']}: {feature['name']}")
    print(f"  Spec file: .specs/features/{slug}.yaml (will be created during SPEC phase)")


def cmd_start_spec(args):
    """Set spec status to in-progress in both product.yaml and spec file."""
    product = load_product()
    feature, spec_entry = find_spec_in_product(product, args.id)
    if not spec_entry:
        print(f"ERROR: Spec {args.id} not found.", file=sys.stderr)
        sys.exit(1)

    spec_entry["status"] = "in-progress"
    _update_feature_status(product, feature)
    save_yaml(PRODUCT_FILE, product)

    # Update spec file if it exists
    spec_data, spec_path = load_spec_file(spec_entry)
    if spec_data:
        spec_data["status"] = "in-progress"
        save_yaml(spec_path, spec_data)
        print(f"Spec {args.id} → in-progress (updated {spec_path})")
    else:
        print(f"Spec {args.id} → in-progress (spec file not yet created)")


def _update_feature_status(product, feature):
    """Derive feature status from its specs."""
    # Preserve manually-set statuses that shouldn't be auto-derived
    if feature.get("status") in ("revised", "deferred", "cut"):
        return
    specs = feature.get("specs", [])
    if not specs:
        return
    statuses = [s.get("status", "planned") for s in specs]
    if all(s == "done" for s in statuses):
        feature["status"] = "done"
    elif any(s == "in-progress" for s in statuses):
        feature["status"] = "in-progress"
    elif any(s == "done" for s in statuses):
        feature["status"] = "in-progress"


def cmd_complete_spec(args):
    """Mark spec as done in product.yaml, spec file, and registry."""
    product = load_product()
    feature, spec_entry = find_spec_in_product(product, args.id)
    if not spec_entry:
        print(f"ERROR: Spec {args.id} not found.", file=sys.stderr)
        sys.exit(1)

    # 1. Update product.yaml
    spec_entry["status"] = "done"
    _update_feature_status(product, feature)
    save_yaml(PRODUCT_FILE, product)
    print(f"Spec {args.id} → done in product.yaml")
    print(f"  Feature {feature['id']} status: {feature.get('status')}")

    # 2. Update spec file
    spec_data, spec_path = load_spec_file(spec_entry)
    if spec_data:
        spec_data["status"] = "done"
        save_yaml(spec_path, spec_data)
        print(f"  Spec file updated: {spec_path}")

        # 3. Update registry for entities created by this spec
        entities = spec_data.get("entities", {})
        creates = entities.get("creates", {})
        if creates:
            registry = load_yaml(REGISTRY_FILE) or {"entities": {}}
            registry.setdefault("entities", {})
            entity_names = creates.keys() if isinstance(creates, dict) else creates
            for name in entity_names:
                if name in registry["entities"]:
                    registry["entities"][name]["status"] = "done"
                    print(f"  Registry: {name} → done")
            save_yaml(REGISTRY_FILE, registry)
    else:
        print(f"  Spec file not found (slug: {spec_entry.get('slug')})")

    # 4. Check for orphaned entities
    _check_orphans(quiet=False)


def _check_orphans(quiet=True):
    """Check for entities whose spec_id references missing spec files."""
    registry = load_yaml(REGISTRY_FILE)
    if not registry or not registry.get("entities"):
        return
    orphans = []
    for name, info in registry["entities"].items():
        slug = info.get("spec_slug", "")
        if slug:
            path = FEATURES_DIR / f"{slug}.yaml"
            if not path.exists():
                orphans.append((name, info.get("spec_id"), slug))
    if orphans and not quiet:
        print("\n  Orphaned entities (spec file missing):")
        for name, sid, slug in orphans:
            print(f"    {name} → spec {sid} ({slug}.yaml not found)")


def cmd_update_description(args):
    """Update a feature's description in product.yaml."""
    product = load_product()
    feature = find_feature(product, args.feature)
    if not feature:
        print(f"ERROR: Feature {args.feature} not found.", file=sys.stderr)
        sys.exit(1)

    feature["description"] = args.desc
    save_yaml(PRODUCT_FILE, product)
    print(f"Feature {feature['id']} description updated.")


def cmd_cut_feature(args):
    """Remove feature from index, output cleanup plan."""
    product = load_product()
    feature = find_feature(product, args.id)
    if not feature:
        print(f"ERROR: Feature {args.id} not found.", file=sys.stderr)
        sys.exit(1)

    print(f"Cutting Feature {feature['id']}: {feature['name']}")
    print()

    # Collect cleanup items
    cleanup = []
    specs = feature.get("specs", [])
    for s in specs:
        path = find_spec_file(s)
        if path:
            cleanup.append(f"  Delete spec file: {path}")
        cleanup.append(f"  Remove spec index: {s['id']} ({s.get('slug', '?')})")

    # Check entity ownership
    registry = load_yaml(REGISTRY_FILE)
    if registry and registry.get("entities"):
        for name, info in registry["entities"].items():
            for s in specs:
                if info.get("spec_id") == s["id"]:
                    cleanup.append(f"  Entity {name} (owned by spec {s['id']}): check dependents, remove or orphan")

    # Check designs/verify artifacts
    for s in specs:
        slug = s.get("slug", "")
        prefix = slug.split("-")[0] if slug else ""
        if prefix:
            for d in SPECS_DIR.glob(f"designs/{prefix}-*"):
                cleanup.append(f"  Delete design: {d}")
            for v in SPECS_DIR.glob(f"verify/{prefix}-*"):
                cleanup.append(f"  Delete verify: {v}")

    # Check regression scenarios
    regression = load_yaml(REGRESSION_FILE)
    if regression and regression.get("scenarios"):
        for scenario in regression["scenarios"]:
            covers = scenario.get("covers", [])
            if any(c.get("feature_id") == args.id for c in covers):
                if len(covers) == 1:
                    cleanup.append(f"  Delete scenario {scenario['id']}: only covers this feature")
                else:
                    cleanup.append(f"  Update scenario {scenario['id']}: remove feature {args.id} from covers")

    # Check dependents
    for f in product.get("features", []):
        if f["id"] != args.id and args.id in f.get("dependencies", []):
            cleanup.append(f"  WARNING: Feature {f['id']} ({f['name']}) depends on this feature — re-plan needed")

    # Remove from product
    product["features"] = [f for f in product["features"] if f["id"] != args.id]
    save_yaml(PRODUCT_FILE, product)
    print(f"Removed Feature {args.id} from product.yaml.")

    if cleanup:
        print("\nCleanup needed (AI must handle):")
        for item in cleanup:
            print(item)
    else:
        print("\nNo additional cleanup needed.")


def cmd_cut_spec(args):
    """Remove a spec from its feature's index."""
    product = load_product()
    feature, spec_entry = find_spec_in_product(product, args.id)
    if not spec_entry:
        print(f"ERROR: Spec {args.id} not found.", file=sys.stderr)
        sys.exit(1)

    feature["specs"] = [s for s in feature.get("specs", []) if s["id"] != args.id]
    _update_feature_status(product, feature)
    save_yaml(PRODUCT_FILE, product)
    print(f"Removed Spec {args.id} from Feature {feature['id']}: {feature['name']}")

    path = find_spec_file(spec_entry)
    if path:
        print(f"  Note: spec file still exists at {path} — delete manually if needed")


def cmd_registry_sync(_args):
    """Rebuild registry.yaml from all spec files."""
    entities = {}

    for path, data in all_spec_files():
        spec_id = data.get("id")
        slug = path.stem
        creates = data.get("entities", {}).get("creates", {})
        status = data.get("status", "planned")
        entity_status = "done" if status == "done" else "planned"

        if isinstance(creates, dict):
            names = creates.keys()
        elif isinstance(creates, list):
            names = creates
        else:
            continue

        for name in names:
            if name in entities:
                existing = entities[name]
                print(f"  WARNING: Entity {name} claimed by spec {existing['spec_id']} AND {spec_id}")
            entities[name] = {
                "spec_id": spec_id,
                "spec_slug": slug,
                "status": entity_status,
            }

    registry = {"entities": entities}
    save_yaml(REGISTRY_FILE, registry)
    print(f"Registry synced: {len(entities)} entities from {sum(1 for _ in all_spec_files())} spec files.")


def cmd_registry_check(args):
    """Check entity conflicts and dependencies for a spec."""
    product = load_product()
    feature, spec_entry = find_spec_in_product(product, args.id)
    if not spec_entry:
        print(f"ERROR: Spec {args.id} not found in product.yaml.", file=sys.stderr)
        sys.exit(1)

    spec_data, spec_path = load_spec_file(spec_entry)
    if spec_data is None:
        print(f"Spec {args.id}: file not yet created — nothing to check.")
        return

    registry = load_yaml(REGISTRY_FILE) or {"entities": {}}
    reg_entities = registry.get("entities", {})
    errors = []
    warnings = []

    # Check creates for conflicts
    creates = spec_data.get("entities", {}).get("creates", {})
    if isinstance(creates, dict):
        create_names = creates.keys()
    elif isinstance(creates, list):
        create_names = creates
    else:
        create_names = []

    for name in create_names:
        if name in reg_entities:
            existing = reg_entities[name]
            if existing.get("spec_id") != args.id:
                errors.append(f"CONFLICT: Entity {name} already claimed by spec {existing['spec_id']} ({existing.get('spec_slug', '?')})")

    # Check requires for existence and status
    requires = spec_data.get("entities", {}).get("requires", [])
    for name in requires:
        if name not in reg_entities:
            errors.append(f"MISSING: Required entity {name} not in registry")
        elif reg_entities[name].get("status") != "done":
            sid = reg_entities[name].get("spec_id", "?")
            errors.append(f"NOT DONE: Required entity {name} (spec {sid}) status: {reg_entities[name].get('status')}")

    # Check feature dependencies
    deps = feature.get("dependencies", [])
    done_features = {f["id"] for f in product.get("features", []) if f.get("status") == "done"}
    for dep_id in deps:
        if dep_id not in done_features:
            dep_feat = find_feature(product, dep_id)
            dep_status = dep_feat.get("status", "?") if dep_feat else "not found"
            errors.append(f"BLOCKED: Dependency feature {dep_id} not done (status: {dep_status})")

    if errors:
        print(f"Spec {args.id} — BLOCKED:")
        for e in errors:
            print(f"  {e}")
        sys.exit(1)
    else:
        print(f"Spec {args.id} — OK (no conflicts, all dependencies met)")
    if warnings:
        for w in warnings:
            print(f"  WARN: {w}")


def cmd_registry_orphans(_args):
    """Find entities whose spec_id references missing spec files."""
    registry = load_yaml(REGISTRY_FILE)
    if not registry or not registry.get("entities"):
        print("No registry found.")
        return

    orphans = []
    for name, info in registry["entities"].items():
        slug = info.get("spec_slug", "")
        if slug:
            path = FEATURES_DIR / f"{slug}.yaml"
            if not path.exists():
                orphans.append((name, info.get("spec_id"), slug))

    if orphans:
        print(f"Orphaned entities ({len(orphans)}):")
        for name, sid, slug in orphans:
            print(f"  {name} → spec {sid} ({slug}.yaml not found)")
    else:
        print("No orphaned entities found.")


def cmd_related_tests(args):
    """Find related features and their test names for T2 regression."""
    product = load_product()
    feature = find_feature(product, args.id)
    if not feature:
        print(f"ERROR: Feature {args.id} not found.", file=sys.stderr)
        sys.exit(1)

    registry = load_yaml(REGISTRY_FILE) or {"entities": {}}
    reg_entities = registry.get("entities", {})

    related_feature_ids = set()

    # 1. Direct dependencies
    for dep_id in feature.get("dependencies", []):
        related_feature_ids.add(dep_id)

    # Collect entity names for this feature (from all its specs)
    feature_creates = set()
    feature_requires = set()
    for spec_entry in feature.get("specs", []):
        spec_data, _ = load_spec_file(spec_entry)
        if spec_data:
            creates = spec_data.get("entities", {}).get("creates", {})
            if isinstance(creates, dict):
                feature_creates.update(creates.keys())
            elif isinstance(creates, list):
                feature_creates.update(creates)
            requires = spec_data.get("entities", {}).get("requires", [])
            feature_requires.update(requires)

    # 2. Features that own required entities
    for entity_name in feature_requires:
        if entity_name in reg_entities:
            owner_slug = reg_entities[entity_name].get("spec_slug", "")
            # Find which feature owns this spec
            for f in product.get("features", []):
                for s in f.get("specs", []):
                    if s.get("slug") == owner_slug:
                        related_feature_ids.add(f["id"])

    # 3. Features that require entities we create
    for entity_name in feature_creates:
        for f in product.get("features", []):
            if f["id"] == args.id:
                continue
            for s in f.get("specs", []):
                spec_data, _ = load_spec_file(s)
                if spec_data:
                    requires = spec_data.get("entities", {}).get("requires", [])
                    if entity_name in requires:
                        related_feature_ids.add(f["id"])

    related_feature_ids.discard(args.id)

    # Collect test names from related features
    print(f"Feature {args.id}: {feature['name']}")
    print(f"Related features: {sorted(related_feature_ids) if related_feature_ids else 'none'}")
    print()

    all_tests = []
    for fid in sorted(related_feature_ids):
        f = find_feature(product, fid)
        if not f:
            continue
        feature_tests = []
        for s in f.get("specs", []):
            spec_data, _ = load_spec_file(s)
            if spec_data:
                for ac in spec_data.get("acceptance_criteria", []):
                    test = ac.get("test")
                    if test:
                        feature_tests.append(test)
        if feature_tests:
            print(f"  Feature {fid} ({f['name']}): {', '.join(feature_tests)}")
            all_tests.extend(feature_tests)

    if not all_tests:
        print("  No related tests found.")
    else:
        print(f"\nTotal related tests: {len(all_tests)}")


def cmd_coverage_report(_args):
    """Show AC coverage by regression scenarios + gaps."""
    product = load_product()
    regression = load_yaml(REGRESSION_FILE)

    if not regression or not regression.get("scenarios"):
        print("No regression scenarios found. Run /develop Integration Check to create them.")
        return

    scenarios = regression["scenarios"]

    # Build coverage map: feature_id -> {ac_id -> [scenario_ids]}
    coverage = {}
    for scenario in scenarios:
        if scenario.get("status") == "outdated":
            continue
        for cover in scenario.get("covers", []):
            fid = cover.get("feature_id")
            if fid not in coverage:
                coverage[fid] = {}
            for ac_id in cover.get("acs", []):
                coverage[fid].setdefault(ac_id, []).append(scenario.get("id", "?"))

    # Report per feature
    total_acs = 0
    covered_acs = 0

    for f in product.get("features", []):
        if f.get("status") in ("cut", "deferred"):
            continue
        fid = f["id"]
        # Collect all ACs from all specs in this feature
        all_acs = []
        for s in f.get("specs", []):
            spec_data, _ = load_spec_file(s)
            if spec_data:
                for ac in spec_data.get("acceptance_criteria", []):
                    all_acs.append(ac.get("id", "?"))

        if not all_acs:
            continue

        feature_coverage = coverage.get(fid, {})
        covered = [ac for ac in all_acs if ac in feature_coverage]
        uncovered = [ac for ac in all_acs if ac not in feature_coverage]

        total_acs += len(all_acs)
        covered_acs += len(covered)

        status_mark = "OK" if not uncovered else "GAP"
        print(f"[{status_mark}] Feature {fid}: {f['name']} — {len(covered)}/{len(all_acs)} ACs covered")
        if uncovered:
            print(f"      Uncovered: {', '.join(uncovered)}")

    print(f"\nTotal: {covered_acs}/{total_acs} ACs covered by regression scenarios")
    if total_acs > 0 and covered_acs < total_acs:
        print(f"Gaps: {total_acs - covered_acs} ACs need regression coverage")


# ─── CLI ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="AI pipeline plan manager")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Features overview + planned specs")
    sub.add_parser("next", help="Next spec to work on")

    p = sub.add_parser("feature", help="One feature's index data")
    p.add_argument("id", type=int)

    p = sub.add_parser("spec-summary", help="Compact summary from spec file")
    p.add_argument("id", type=int)

    p = sub.add_parser("add-feature", help="Add feature to index")
    p.add_argument("--name", required=True)
    p.add_argument("--deps", default=None, help="Comma-separated dependency feature IDs")
    p.add_argument("--creates", default=None, help="Comma-separated entity names this feature creates")
    p.add_argument("--requires", default=None, help="Comma-separated entity names this feature requires")

    p = sub.add_parser("add-spec", help="Add spec index entry to feature")
    p.add_argument("--feature", type=int, required=True)
    p.add_argument("--title", required=True)

    p = sub.add_parser("start-spec", help="Start a spec (in-progress)")
    p.add_argument("id", type=int)

    p = sub.add_parser("complete-spec", help="Complete a spec (done)")
    p.add_argument("id", type=int)

    p = sub.add_parser("update-description", help="Update feature description")
    p.add_argument("--feature", type=int, required=True)
    p.add_argument("--desc", required=True)

    p = sub.add_parser("cut-feature", help="Cut a feature")
    p.add_argument("id", type=int)

    p = sub.add_parser("cut-spec", help="Cut a spec")
    p.add_argument("id", type=int)

    sub.add_parser("registry-sync", help="Rebuild registry from spec files")

    p = sub.add_parser("registry-check", help="Check entity conflicts for a spec")
    p.add_argument("id", type=int)

    sub.add_parser("registry-orphans", help="Find orphaned entities")

    p = sub.add_parser("related-tests", help="Related features + test names (T2)")
    p.add_argument("id", type=int)

    sub.add_parser("coverage-report", help="AC coverage by regression scenarios")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    cmd_map = {
        "status": cmd_status,
        "next": cmd_next,
        "feature": cmd_feature,
        "spec-summary": cmd_spec_summary,
        "add-feature": cmd_add_feature,
        "add-spec": cmd_add_spec,
        "start-spec": cmd_start_spec,
        "complete-spec": cmd_complete_spec,
        "update-description": cmd_update_description,
        "cut-feature": cmd_cut_feature,
        "cut-spec": cmd_cut_spec,
        "registry-sync": cmd_registry_sync,
        "registry-check": cmd_registry_check,
        "registry-orphans": cmd_registry_orphans,
        "related-tests": cmd_related_tests,
        "coverage-report": cmd_coverage_report,
    }

    cmd_map[args.command](args)


if __name__ == "__main__":
    main()
