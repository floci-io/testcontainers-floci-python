#!/usr/bin/env python3
"""Compare executable observations with a bounded behavior contract and native test proof."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

LANGUAGES = ("go", "node", "python", "dotnet")
EXCLUDE = {
    ".git",
    ".behavior-results",
    "node_modules",
    ".venv",
    "__pycache__",
    "bin",
    "obj",
    "target",
    "coverage",
    "dist",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}
ROOTS = {
    "go": ("internal", "flociaws", "flociaz", "flocigcp", "flocioci", "examples"),
    "node": ("src", "tests", "test"),
    "python": ("floci", "tests"),
    "dotnet": ("src", "tests"),
}
PINS = Path(".github/docker-images.txt")


def pinned_aws_image(root):
    """Return the AWS contract image the repo's tests pin, or None without a pins file."""
    path = root / PINS
    if not path.is_file():
        return None
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line.startswith("floci/floci:"):
            return line
    return None


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def source_hash(root, language):
    """Hash exact source/test/dependency inputs, independent of Git and dirty status."""
    files = set()
    for name in ROOTS[language] + ("scripts", "contract"):
        path = root / name
        if path.exists():
            for p in path.rglob("*"):
                if (
                    p.is_file()
                    and not p.is_symlink()
                    and not (set(p.relative_to(root).parts) & EXCLUDE)
                ):
                    files.add(p)
    suffixes = {
        ".go",
        ".mod",
        ".sum",
        ".json",
        ".toml",
        ".lock",
        ".props",
        ".targets",
        ".sln",
        ".slnx",
        ".csproj",
    }
    for p in root.iterdir():
        if p.is_file() and not p.is_symlink() and p.suffix in suffixes:
            files.add(p)
    if (root / PINS).is_file():
        files.add(root / PINS)
    h = hashlib.sha256()
    for p in sorted(files):
        name = p.relative_to(root).as_posix().encode()
        data = p.read_bytes()
        h.update(len(name).to_bytes(8, "big") + name + len(data).to_bytes(8, "big") + data)
    return h.hexdigest()


def native_results(path, kind):
    results = {}

    def add(name, state):
        # Any failed/skipped duplicate prevents a passing name from masking it.
        old = results.get(name)
        results[name] = state if old is None or old == "pass" else old

    if kind == "go":
        for line in path.read_text().splitlines():
            item = json.loads(line)
            if not item.get("Test") and item.get("Action") == "fail":
                add("__package_failure__", "fail")
            if item.get("Test") and item.get("Action") in ("pass", "fail", "skip"):
                add(item["Package"] + "/" + item["Test"], item["Action"])
    elif kind == "jest":
        report = json.loads(path.read_text())
        if report.get("numFailedTestSuites", 0) or report.get("numFailedTests", 0):
            add("__suite_failure__", "fail")
        for suite in report.get("testResults", []):
            for item in suite.get("assertionResults", []):
                add(
                    item["fullName"],
                    {"passed": "pass", "failed": "fail"}.get(item.get("status"), "skip"),
                )
    else:
        tree = ET.parse(path)
        for item in tree.iter():
            tag = item.tag.rsplit("}", 1)[-1]
            if kind == "pytest" and tag == "testcase":
                state = "pass"
                for child in item:
                    t = child.tag.rsplit("}", 1)[-1]
                    if t in ("failure", "error"):
                        state = "fail"
                    elif t == "skipped" and state != "fail":
                        state = "skip"
                add(item.get("classname", "") + "." + item.get("name", ""), state)
            elif kind == "trx" and tag == "UnitTestResult":
                add(
                    item.get("testName", ""),
                    "pass"
                    if item.get("outcome") == "Passed"
                    else ("skip" if item.get("outcome") in ("NotExecuted", "Skipped") else "fail"),
                )
    return results


def verify(
    contract, evidence, native, language, expected_hash, actual_hash, tier="unit", extra_required=()
):
    errors = []
    if evidence.get("schema") != 1 or evidence.get("language") != language:
        errors.append("evidence schema/language mismatch")
    if (
        not expected_hash
        or expected_hash != actual_hash
        or evidence.get("input_sha256") != expected_hash
    ):
        errors.append("source input hash mismatch (stale or different tested inputs)")
    if evidence.get("contract_sha256") != digest(contract):
        errors.append("semantic contract digest mismatch")
    if any(state == "fail" for state in native.values()):
        errors.append("native test report contains a failure")
    seen = set()
    selected = 0
    for row in evidence.get("results", []):
        cid = row.get("case_id")
        if cid in seen:
            errors.append("duplicate case: " + str(cid))
        seen.add(cid)
        spec = contract.get("cases", {}).get(cid)
        if not spec:
            errors.append("unknown case: " + str(cid))
            continue
        if spec["tier"] != tier:
            continue
        selected += 1
        if row.get("tier") != spec["tier"]:
            errors.append(cid + ": evidence tier mismatch")
        if row.get("status") != "pass":
            errors.append(cid + ": did not pass")
        if native.get(row.get("test_id")) != "pass":
            errors.append(cid + ": native test missing, failed or skipped")
        if json.dumps(row.get("observed"), sort_keys=True) != json.dumps(
            spec["expected"], sort_keys=True
        ):
            errors.append(cid + ": observed behavior differs from contract")
        if spec["tier"] in ("runtime", "sdk"):
            runtime = row.get("runtime", {})
            if runtime.get("image") != contract["reference"]["aws_image"]:
                errors.append(
                    cid
                    + ": tested image "
                    + str(runtime.get("image"))
                    + " is not the contract reference "
                    + contract["reference"]["aws_image"]
                )
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", str(runtime.get("image_id", ""))):
                errors.append(cid + ": missing tested image identity")
    if not selected:
        errors.append("no evidence for selected tier: " + tier)
    required = [
        cid for cid in contract["required"][language] if contract["cases"][cid]["tier"] == tier
    ] + list(extra_required)
    for cid in required:
        if cid not in contract["cases"] or contract["cases"][cid]["tier"] != tier:
            errors.append("invalid required case for tier: " + cid)
        if cid not in seen:
            errors.append("required case missing: " + cid)
    return errors


class CheckerTests(unittest.TestCase):
    def test_negative_evidence(self):
        contract = {
            "cases": {"one": {"tier": "unit", "expected": {"n": 1}}},
            "required": {"go": ["one"]},
        }
        good = {
            "schema": 1,
            "language": "go",
            "input_sha256": "abc",
            "contract_sha256": digest(contract),
            "results": [
                {
                    "case_id": "one",
                    "tier": "unit",
                    "status": "pass",
                    "test_id": "p/Test",
                    "observed": {"n": 1},
                }
            ],
        }
        self.assertEqual(verify(contract, good, {"p/Test": "pass"}, "go", "abc", "abc"), [])
        for state in ("fail", "skip", None):
            self.assertTrue(verify(contract, good, {"p/Test": state}, "go", "abc", "abc"))
        self.assertTrue(verify(contract, good, {"p/Test": "pass"}, "go", "abc", "dirty"))
        for field, value in [
            ("results", []),
            ("input_sha256", "stale"),
            ("contract_sha256", "stale"),
        ]:
            bad = dict(good)
            bad[field] = value
            self.assertTrue(verify(contract, bad, {"p/Test": "pass"}, "go", "abc", "abc"))
        bad = json.loads(json.dumps(good))
        bad["results"][0]["observed"]["n"] = 2
        self.assertTrue(verify(contract, bad, {"p/Test": "pass"}, "go", "abc", "abc"))
        bad = json.loads(json.dumps(good))
        bad["results"][0]["tier"] = "sdk"
        self.assertTrue(verify(contract, bad, {"p/Test": "pass"}, "go", "abc", "abc"))

    def test_native_formats(self):
        fixtures = {
            "go": (
                '{"Package":"p","Test":"Test","Action":"pass"}\n{"Package":"p","Test":"Test","Action":"skip"}',
                "p/Test",
                "skip",
            ),
            "jest": (
                '{"testResults":[{"assertionResults":[{"fullName":"test","status":"pending"}]}]}',
                "test",
                "skip",
            ),
            "pytest": (
                (
                    '<testsuites><testsuite><testcase classname="p" name="test"><'
                    "failure/></testcase></testsuite></testsuites>"
                ),
                "p.test",
                "fail",
            ),
            "trx": (
                (
                    '<TestRun xmlns="urn:test"><Results><UnitTestResult testName='
                    '"p.test" outcome="Passed"/></Results></TestRun>'
                ),
                "p.test",
                "pass",
            ),
        }
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "native"
            for kind, (text, key, status) in fixtures.items():
                p.write_text(text)
                self.assertEqual(native_results(p, kind).get(key), status)

    def test_pinned_aws_image_is_hashed_and_parsed(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            self.assertIsNone(pinned_aws_image(p))
            (p / ".github").mkdir()
            pins = p / PINS
            pins.write_text("# pins\nfloci/floci-az:0.18.0\nfloci/floci:2.7.0  # contract\n")
            self.assertEqual(pinned_aws_image(p), "floci/floci:2.7.0")
            a = source_hash(p, "go")
            pins.write_text("floci/floci:2.8.0\n")
            self.assertNotEqual(a, source_hash(p, "go"))

    def test_dirty_source_and_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "flociaws").mkdir()
            f = p / "flociaws/a.go"
            f.write_text("before")
            a = source_hash(p, "go")
            f.write_text("after")
            self.assertNotEqual(a, source_hash(p, "go"))
            a = source_hash(p, "go")
            (p / ".behavior-results").mkdir()
            (p / ".behavior-results/result.json").write_text("{}")
            self.assertEqual(a, source_hash(p, "go"))

    def test_all_native_terminal_states(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "report"
            for state in ("pass", "fail", "skip"):
                documents = {
                    "go": ("p/Test", json.dumps({"Package": "p", "Test": "Test", "Action": state})),
                    "jest": (
                        "Test",
                        json.dumps(
                            {
                                "testResults": [
                                    {
                                        "assertionResults": [
                                            {
                                                "fullName": "Test",
                                                "status": {
                                                    "pass": "passed",
                                                    "fail": "failed",
                                                    "skip": "pending",
                                                }[state],
                                            }
                                        ]
                                    }
                                ]
                            }
                        ),
                    ),
                    "pytest": (
                        "p.Test",
                        '<testsuite><testcase classname="p" name="Test">'
                        + {"pass": "", "fail": "<failure/>", "skip": "<skipped/>"}[state]
                        + "</testcase></testsuite>",
                    ),
                    "trx": (
                        "p.Test",
                        '<TestRun><UnitTestResult testName="p.Test" outcome="'
                        + {"pass": "Passed", "fail": "Failed", "skip": "NotExecuted"}[state]
                        + '"/></TestRun>',
                    ),
                }
                for kind, (name, text) in documents.items():
                    p.write_text(text)
                    self.assertEqual(native_results(p, kind)[name], state)
                    self.assertNotIn("missing-test", native_results(p, kind))

    def test_result_types_and_identity(self):
        contract = {
            "cases": {"one": {"tier": "unit", "expected": {"enabled": True}}},
            "required": {"go": ["one"]},
        }
        good = {
            "schema": 1,
            "language": "go",
            "input_sha256": "source",
            "contract_sha256": digest(contract),
            "results": [
                {
                    "case_id": "one",
                    "tier": "unit",
                    "status": "pass",
                    "test_id": "test",
                    "observed": {"enabled": True},
                }
            ],
        }
        for mutation in ("type", "duplicate", "unknown", "skipped", "missing-native"):
            bad = json.loads(json.dumps(good))
            native = {"test": "pass"}
            if mutation == "type":
                bad["results"][0]["observed"]["enabled"] = 1
            if mutation == "duplicate":
                bad["results"] *= 2
            if mutation == "unknown":
                bad["results"][0]["case_id"] = "unknown"
            if mutation == "skipped":
                bad["results"][0]["status"] = "skip"
            if mutation == "missing-native":
                native = {}
            self.assertTrue(verify(contract, bad, native, "go", "source", "source"), mutation)

    def test_run_freshness_and_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "contract").mkdir()
            (root / "floci").mkdir()
            (root / "floci/source.py").write_text("original")
            contract = {
                "cases": {"one": {"tier": "unit", "expected": {"value": 1}}},
                "required": {"python": ["one"]},
            }
            (root / "contract/service-behavior.json").write_text(json.dumps(contract))
            results = root / ".behavior-results/results.json"
            native = root / ".behavior-results/native.xml"
            results.parent.mkdir()
            results.write_text("previous failed evidence")
            native.write_text("previous failed native report")
            producer = (
                "import os,json,pathlib;pathlib.Path(os.environ['BEHAVIOR_RES"
                "ULTS']).write_text(json.dumps({'schema':1,'language':'python"
                "','input_sha256':os.environ['BEHAVIOR_INPUT_SHA256'],'contra"
                "ct_sha256':os.environ['BEHAVIOR_CONTRACT_SHA256'],'results':"
                "[{'case_id':'one','tier':'unit','status':'pass','test_id':'p"
                ".test','observed':{'value':1}}]}));pathlib.Path('.behavior-r"
                "esults/native.xml').write_text('<testsuite><testcase classna"
                'me="p" name="test"/></testsuite>\')'
            )
            command = [
                sys.executable,
                str(Path(__file__).resolve()),
                "run",
                "--root",
                str(root),
                "--language",
                "python",
                "--results",
                str(results),
                "--native",
                str(native),
                "--format",
                "pytest",
                "--execute",
                sys.executable,
                "-c",
            ]
            self.assertEqual(
                subprocess.run(command + [producer], capture_output=True).returncode, 0
            )
            archived = list((results.parent / "archive").rglob("results.json"))
            self.assertTrue(archived)
            self.assertEqual(archived[0].read_text(), "previous failed evidence")
            # A successful command that writes nothing cannot reuse the previous pass.
            self.assertNotEqual(
                subprocess.run(command + ["pass"], capture_output=True).returncode, 0
            )
            self.assertNotEqual(
                subprocess.run(
                    command + [producer + ";pathlib.Path('floci/source.py').write_text('mutated')"],
                    capture_output=True,
                ).returncode,
                0,
            )
            # Preserve npm's inner -- unchanged (the producer exits success only if retained).
            argv_probe = "import sys;raise SystemExit(0 if sys.argv[1:]==['--','sentinel'] else 1)"
            result = subprocess.run(command + [argv_probe, "--", "sentinel"], capture_output=True)
            self.assertNotIn(b"Native test command failed", result.stderr)
            # Report paths outside owned output tree cannot be archived or overwritten.
            unsafe = list(command)
            unsafe[unsafe.index(str(results))] = str(root / "floci/source.py")
            self.assertNotEqual(
                subprocess.run(unsafe + [producer], capture_output=True).returncode, 0
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("hashes", "check", "run", "self-test"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--language", choices=LANGUAGES)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--format", choices=("go", "jest", "pytest", "trx"))
    parser.add_argument("--expected-input-sha256", default=os.environ.get("BEHAVIOR_INPUT_SHA256"))
    parser.add_argument("--tier", choices=("unit", "runtime", "sdk"), default="unit")
    parser.add_argument("--require-case", action="append", default=[])
    parser.add_argument("--shell", action="store_true")
    parser.add_argument(
        "--execute",
        nargs=argparse.REMAINDER,
        help="run native command; Go JSON stdout is captured as --native",
    )
    argv = sys.argv[1:]
    execute = None
    if "--execute" in argv:
        index = argv.index("--execute")
        execute, argv = argv[index + 1 :], argv[:index]
    args = parser.parse_args(argv)
    args.execute = execute
    if args.command == "self-test":
        return (
            0
            if unittest.TextTestRunner()
            .run(unittest.defaultTestLoader.loadTestsFromTestCase(CheckerTests))
            .wasSuccessful()
            else 1
        )
    if not args.language:
        parser.error("--language required")
    contract = json.loads((args.root / "contract/service-behavior.json").read_text())
    inputs = source_hash(args.root, args.language)
    hashes = {"input_sha256": inputs, "contract_sha256": digest(contract)}
    if args.command == "hashes":
        if args.shell:
            print("export BEHAVIOR_INPUT_SHA256=" + inputs)
            print("export BEHAVIOR_CONTRACT_SHA256=" + hashes["contract_sha256"])
        else:
            print(json.dumps(hashes))
        return 0
    if not args.results or not args.native or not args.format:
        parser.error("--results, --native, --format required")
    pinned = pinned_aws_image(args.root)
    if args.tier in ("runtime", "sdk") and pinned and pinned != contract["reference"]["aws_image"]:
        print(
            str(PINS)
            + " pins "
            + pinned
            + " but contract reference.aws_image is "
            + contract["reference"]["aws_image"]
            + ": re-verify the behavior contract on the new image and update reference.aws_image",
            file=sys.stderr,
        )
        return 1
    if args.command == "run":
        if args.expected_input_sha256 and args.expected_input_sha256 != inputs:
            print("Explicit expected input hash differs from actual test tree", file=sys.stderr)
            return 1
        if not args.execute:
            parser.error("run requires --execute COMMAND ...")
        args.root = args.root.resolve()
        args.results = args.results.resolve()
        args.native = args.native.resolve()
        output_root = args.root / ".behavior-results"
        for path in (args.results, args.native):
            try:
                path.relative_to(output_root)
            except ValueError:
                parser.error("run reports must be inside the owned .behavior-results directory")
            if path.is_symlink():
                parser.error("report paths must not be symlinks")
        if args.results == args.native:
            parser.error("results and native paths must differ")
        archive = output_root / "archive" / str(time.time_ns())
        for path in (args.results, args.native):
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                archive.mkdir(parents=True, exist_ok=True)
                destination = archive / path.relative_to(output_root)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), str(destination))
        env = dict(
            os.environ,
            BEHAVIOR_RESULTS=str(args.results),
            BEHAVIOR_INPUT_SHA256=inputs,
            BEHAVIOR_CONTRACT_SHA256=hashes["contract_sha256"],
        )
        if args.format == "go":
            with args.native.open("w") as stream:
                code = subprocess.run(
                    args.execute, cwd=args.root, env=env, stdout=stream
                ).returncode
        else:
            code = subprocess.run(args.execute, cwd=args.root, env=env).returncode
        if code:
            print("Native test command failed: " + str(code), file=sys.stderr)
            return 1
        args.expected_input_sha256 = inputs
        if source_hash(args.root, args.language) != inputs:
            print("Source inputs changed during native test execution", file=sys.stderr)
            return 1
    try:
        errors = verify(
            contract,
            json.loads(args.results.read_text()),
            native_results(args.native, args.format),
            args.language,
            args.expected_input_sha256,
            inputs,
            args.tier,
            args.require_case,
        )
    except (ValueError, KeyError, TypeError, OSError, ET.ParseError) as exc:
        errors = ["invalid or missing evidence: " + str(exc)]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    if args.command == "check":
        print("Diagnostic check only: use run to ensure fresh native execution/artifacts.")
    print("Behavior observations and native test proof passed for " + args.language)
    return 0


if __name__ == "__main__":
    sys.exit(main())
