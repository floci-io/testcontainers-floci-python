"""Offline service/property source inventory and non-regression check.

This checks source presence. Unit and SDK tests establish public wiring and behavior.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path

PREFIXES = {
    "aws": "FLOCI_SERVICES_",
    "az": "FLOCI_AZ_SERVICES_",
    "gcp": "FLOCI_GCP_SERVICES_",
    "oci": "FLOCI_OCI_SERVICES_",
}
ROOTS = {
    "python": {c: ["floci/" + c] for c in PREFIXES},
    "node": {c: ["src/" + c] for c in PREFIXES},
    "go": {c: ["floci" + c] for c in PREFIXES},
    "dotnet": {
        c: ["src/Floci.Testcontainers." + n]
        for c, n in [("aws", "Aws"), ("az", "Az"), ("gcp", "Gcp"), ("oci", "Oci")]
    },
}
SUFFIX = {"python": ".py", "node": ".ts", "go": ".go", "dotnet": ".cs"}


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def strip_comments(source: str, mask_strings: bool = False) -> str:
    """Remove C-style comments while preserving string contents and source offsets.

    Quote masking lets the Go scanner distinguish calls from examples in raw strings.
    This is a source scanner, not a compiler.
    """
    out = list(source)
    index = 0
    while index < len(source):
        char = source[index]
        if char in {'"', "'", "`"}:
            quote, start = char, index
            verbatim = quote == '"' and index > 0 and source[index - 1] == "@"
            index += 1
            while index < len(source):
                if source[index] == quote:
                    if verbatim and index + 1 < len(source) and source[index + 1] == quote:
                        index += 2
                        continue
                    index += 1
                    break
                if source[index] == "\\" and quote != "`" and not verbatim:
                    index += 2
                else:
                    index += 1
            if mask_strings:
                for offset in range(start, min(index, len(source))):
                    if source[offset] != "\n":
                        out[offset] = " "
            continue
        if source.startswith("//", index) or source.startswith("/*", index):
            start = index
            if source.startswith("//", index):
                end = source.find("\n", index + 2)
                index = len(source) if end < 0 else end
            else:
                end = source.find("*/", index + 2)
                index = len(source) if end < 0 else end + 2
            for offset in range(start, index):
                if source[offset] != "\n":
                    out[offset] = " "
            continue
        index += 1
    return "".join(out)


def python_literal_keys(tree: ast.AST, prefix: str) -> set[str]:
    """Read code string constants, ignoring comments and module/class/function docs."""
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                value = node.body[0].value
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    docs.add(id(value))
    return {
        key
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs
        for key in re.findall(re.escape(prefix) + r"[A-Z0-9_]+", node.value)
        if not key.endswith("_")
    }


def go_calls(source: str):
    """Yield complete literal-token calls, including nested and raw-string arguments."""
    source = strip_comments(source)
    code = strip_comments(source, mask_strings=True)
    for call in re.finditer(r"\bapplyService\s*\(", code):
        token = re.match(r'\s*"([A-Z0-9_]+)"', source[call.end() :])
        if token is None:
            continue
        depth, quote, escaped = 1, None, False
        end = call.end() + token.end()
        start = end
        while end < len(source):
            char = source[end]
            if quote:
                if escaped:
                    escaped = False
                elif char == "\\" and quote != "`":
                    escaped = True
                elif char == quote:
                    quote = None
            elif char in {'"', "'", "`"}:
                quote = char
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    break
            end += 1
        if depth:
            raise ValueError("Unbalanced Go service application")
        yield token[1], source[start:end]


def go_settings(arguments: str) -> set[str]:
    """Extract setting names from code rather than quoted examples in argument values."""
    fields = set()
    code = strip_comments(arguments, mask_strings=True)
    for setting in re.finditer(r"\bsetting\s*\{", code):
        value = re.match(r'\s*"([A-Z0-9_]+)"', arguments[setting.end() :])
        if value:
            fields.add(value[1])
    return fields


def inventory(root: Path, language: str) -> dict[str, list[str]]:
    result = {}
    for cloud, roots in ROOTS[language].items():
        keys = set()
        prefix = PREFIXES[cloud]
        for folder in roots:
            for path in (root / folder).rglob("*" + SUFFIX[language]):
                if path.name.endswith("_test.go") or any(
                    part in {"bin", "obj", "node_modules", "dist", "__pycache__"}
                    for part in path.parts
                ):
                    continue
                source = path.read_text(encoding="utf-8")
                tree = ast.parse(source) if language == "python" else None
                if tree is not None:
                    keys.update(python_literal_keys(tree, prefix))
                else:
                    source = strip_comments(source)
                    keys.update(
                        key
                        for key in re.findall(re.escape(prefix) + r"[A-Z0-9_]+", source)
                        if not key.endswith("_")
                    )
                if language == "dotnet":
                    token = re.search(r'ServiceKey\s*=>\s*"([A-Z0-9_]+)"', source)
                    if token:
                        fields = {"ENABLED"} | set(
                            re.findall(r'env\[prefix\s*\+\s*"([A-Z0-9_]+)"\]', source)
                        )
                        if "MockableServiceConfig" in source:
                            fields.add("MOCKED" if cloud == "az" else "MOCK")
                        keys.update(prefix + token[1] + "_" + field for field in fields)
                elif language == "node":
                    for block in re.split(r"(?=export class\s)", source):
                        token = re.search(r"super\('([A-Z0-9_]+)'", block)
                        if token:
                            fields = {"ENABLED"} | set(re.findall(r"\bset\('([A-Z0-9_]+)'", block))
                            if "MockableServiceConfig" in block:
                                fields.add("MOCKED" if cloud == "az" else "MOCK")
                            keys.update(prefix + token[1] + "_" + field for field in fields)
                elif language == "go":
                    for token, arguments in go_calls(source):
                        fields = {"ENABLED"} | go_settings(arguments)
                        keys.update(prefix + token + "_" + field for field in fields)
                elif language == "python":
                    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
                    byname = {n.name: n for n in classes}

                    def fields_of(
                        node: ast.ClassDef, seen: set[str], types: dict[str, ast.ClassDef]
                    ) -> set[str]:
                        if node.name in seen:
                            return set()
                        seen.add(node.name)
                        fields = {
                            key.value
                            for n in ast.walk(node)
                            if isinstance(n, ast.Dict)
                            for key in n.keys
                            if isinstance(key, ast.Constant)
                            and isinstance(key.value, str)
                            and re.fullmatch("[A-Z0-9_]+", key.value)
                        }
                        fields.update(
                            n.slice.value
                            for n in ast.walk(node)
                            if isinstance(n, ast.Subscript)
                            and isinstance(n.slice, ast.Constant)
                            and isinstance(n.slice.value, str)
                            and re.fullmatch("[A-Z0-9_]+", n.slice.value)
                        )
                        for base in node.bases:
                            if isinstance(base, ast.Name) and base.id in types:
                                fields.update(fields_of(types[base.id], seen, types))
                        return fields

                    for node in classes:
                        token = next(
                            (
                                n.value.value
                                for n in node.body
                                if isinstance(n, ast.AnnAssign)
                                and isinstance(n.target, ast.Name)
                                and n.target.id == "TOKEN"
                                and isinstance(n.value, ast.Constant)
                            ),
                            None,
                        )
                        if token:
                            keys.update(
                                prefix + token + "_" + field
                                for field in fields_of(node, set(), byname) | {"ENABLED"}
                            )
        result[cloud] = sorted(keys)
    return result


def payload_digest(value: dict, checksum: str) -> str:
    return digest({key: item for key, item in value.items() if key != checksum})


def check(reference: dict, baseline: dict, observed: dict) -> list[str]:
    failures = []
    if reference.get("schema") != 1 or payload_digest(
        reference, "inventory_sha256"
    ) != reference.get("inventory_sha256"):
        failures.append("Reference inventory schema/digest mismatch")
    if baseline.get("schema") != 1 or payload_digest(baseline, "baseline_sha256") != baseline.get(
        "baseline_sha256"
    ):
        failures.append("Baseline schema/digest mismatch")
    if baseline.get("language") not in ROOTS:
        failures.append("Unknown baseline language")
    if baseline.get("reference_inventory_sha256") != reference.get("inventory_sha256"):
        failures.append("Baseline belongs to a different reference inventory")
    revisions = [reference.get("java_commit", "")] + list(
        reference.get("emulator_commits", {}).values()
    )
    if len(revisions) != 5 or any(
        not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value)
        for value in revisions
    ):
        failures.append("Reference source revisions must be five complete commit IDs")
    if set(reference.get("clouds", {})) != set(PREFIXES) or set(
        baseline.get("source_keys", {})
    ) != set(PREFIXES):
        return failures + ["Reference/baseline must contain every supported cloud"]
    for cloud in PREFIXES:
        spec = reference["clouds"][cloud]
        required = {"accepted_keys", "documented_extra_keys", "java_services"}
        if set(spec) != required:
            failures.append(cloud + ": invalid reference inventory fields")
            continue
        extras = spec["documented_extra_keys"]
        if not isinstance(extras, dict) or not all(
            isinstance(key, str) and isinstance(reason, str) and reason.strip()
            for key, reason in extras.items()
        ):
            failures.append(cloud + ": extra keys need explicit explanations")
            continue
        lists = [spec["accepted_keys"], spec["java_services"], baseline["source_keys"][cloud]]
        if any(
            not isinstance(items, list)
            or not all(isinstance(item, str) for item in items)
            or len(items) != len(set(items))
            for items in lists
        ):
            failures.append(cloud + ": inventories must be lists of unique strings")
            continue
        accepted = set(spec["accepted_keys"]) | set(spec["documented_extra_keys"])
        unknown = set(observed[cloud]) - accepted
        missing = set(baseline["source_keys"][cloud]) - set(observed[cloud])
        if unknown:
            failures.append(cloud + ": unrecognized source keys: " + ", ".join(sorted(unknown)))
        if missing:
            failures.append(cloud + ": source inventory regressed: " + ", ".join(sorted(missing)))
    return failures


def self_test(reference: dict, baseline: dict, observed: dict) -> int:
    import copy

    count = 0

    def verify(condition: bool) -> None:
        nonlocal count
        if not condition:
            raise AssertionError("Service inventory fixture failed: " + str(count + 1))
        count += 1

    sample = (
        'x.applyService("ONE", true) }\n'
        'x.applyService("TWO", true, setting{"A", strconv.Itoa(2)}, '
        'setting{"B", "value)"}) }'
    )
    verify(
        [(token, len(re.findall(r"setting\{", body))) for token, body in go_calls(sample)]
        == [("ONE", 0), ("TWO", 2)]
    )
    verify(list(go_calls('x.applyService("RAW", true, setting{"A", `value)"`})'))[0][0] == "RAW")
    verify(
        not list(
            go_calls('// x.applyService("COMMENT", true)\nconst s = `x.applyService("TEXT", true)`')
        )
    )
    try:
        list(go_calls('x.applyService("BROKEN", nested(1)'))
    except ValueError:
        verify(True)
    else:
        verify(False)
    commented = '/* FLOCI_SERVICES_OLD_ENABLED */\n"http://valid"; // FLOCI_SERVICES_OLD_ENABLED\n'
    cleaned = strip_comments(commented)
    verify("FLOCI_SERVICES_OLD_ENABLED" not in cleaned)
    verify('"http://valid"' in cleaned)
    tree = ast.parse(
        '"""FLOCI_SERVICES_DOC_ENABLED"""\n'
        "# FLOCI_SERVICES_COMMENT_ENABLED\n"
        'x = "FLOCI_SERVICES_REAL_ENABLED"'
    )
    verify(python_literal_keys(tree, "FLOCI_SERVICES_") == {"FLOCI_SERVICES_REAL_ENABLED"})
    verify(go_settings('setting{"REAL", `setting{"TEXT", "value"}`}') == {"REAL"})
    verify(not check(reference, baseline, observed))
    for cloud in PREFIXES:
        altered = copy.deepcopy(observed)
        altered[cloud].append(PREFIXES[cloud] + "UNKNOWN_SERVICE_ENABLED")
        verify(bool(check(reference, baseline, altered)))
        altered = copy.deepcopy(observed)
        altered[cloud].append(
            PREFIXES[cloud] + reference["clouds"][cloud]["java_services"][0] + "_FUTURE_PROPERTY"
        )
        verify(bool(check(reference, baseline, altered)))
        if baseline["source_keys"][cloud]:
            altered = copy.deepcopy(observed)
            key = next(
                (key for key in baseline["source_keys"][cloud] if not key.endswith("_ENABLED")),
                baseline["source_keys"][cloud][0],
            )
            altered[cloud].remove(key)
            verify(bool(check(reference, baseline, altered)))
    changed = copy.deepcopy(reference)
    changed["clouds"]["aws"]["accepted_keys"].append("FLOCI_SERVICES_UNKNOWN_ENABLED")
    verify(bool(check(changed, baseline, observed)))
    changed = copy.deepcopy(reference)
    changed["java_commit"] = "0" * 40
    verify(bool(check(changed, baseline, observed)))
    changed = copy.deepcopy(reference)
    changed["emulator_commits"]["floci-aws"] = "0" * 40
    verify(bool(check(changed, baseline, observed)))
    changed = copy.deepcopy(baseline)
    changed["source_keys"]["aws"] = []
    verify(bool(check(reference, changed, observed)))
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    reference = json.loads((root / "contract/service-parity-reference.json").read_text())
    baseline = json.loads((root / "contract/service-parity-baseline.json").read_text())
    if baseline.get("language") not in ROOTS:
        raise SystemExit("Unknown baseline language")
    observed = inventory(root, baseline["language"])
    failures = check(reference, baseline, observed)
    if failures:
        raise SystemExit("\n".join(failures))
    if args.self_test:
        count = self_test(reference, baseline, observed)
        if not args.json:
            print(f"Self-tests: {count} checks passed")
    report = {}
    for cloud in PREFIXES:
        present = {key for key in observed[cloud] if key.endswith("_ENABLED")}
        target = {
            PREFIXES[cloud] + token + "_ENABLED"
            for token in reference["clouds"][cloud]["java_services"]
        }
        report[cloud] = {
            "recognized_services": len(present & target),
            "java_reference_services": len(target),
            "source_property_keys": len(observed[cloud]),
            "missing_java_services": sorted(target - present),
            "evidence": "static source only; behavior requires unit/integration evidence",
        }
    print(
        json.dumps(report, indent=2)
        if args.json
        else "\n".join(
            f"{c}: {v['recognized_services']}/{v['java_reference_services']} "
            f"Java service entries; {v['source_property_keys']} source keys"
            for c, v in report.items()
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
