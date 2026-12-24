import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "portfolio_orcid_mcp"))
os.chdir(ROOT)

import case_tools


class CaseToolsTests(unittest.TestCase):
    def test_all_case_reports_meet_the_completion_gate(self):
        data = json.loads(case_tools.CASES_PATH.read_text(encoding="utf-8"))
        results = [json.loads(case_tools.validate_case_report(case["id"])) for case in data["cases"]]

        self.assertEqual(len(results), 5)
        self.assertTrue(all(result["ready_for_complete"] for result in results))

    def test_orcid_intake_accepts_only_grounded_unverified_candidates(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            report_path = root / "case-report.md"
            report_path.write_text(
                "## Backend API Subdomain (Infrastructure)\n\n"
                "## Sources/References\n"
                "1. https://docs.example.test/architecture\n"
                "2. https://status.example.test/\n",
                encoding="utf-8",
            )
            case = {
                "id": "case-test",
                "title": "Test System",
                "url": "https://example.test",
                "focus": "Test focus",
                "report_path": str(report_path),
                "orcid_eligibility": "unverified",
            }
            cases_path = root / "cases.json"
            cases_path.write_text(json.dumps({"cases": [case]}), encoding="utf-8")
            intake_path = root / "orcid-intake.json"
            intake_path.write_text(json.dumps({"candidates": [{
                "case_id": "case-test",
                "title": "Test System",
                "canonical_url": "https://example.test",
                "work_type": "software",
                "short_description": "Test focus",
                "external_identifier": {
                    "type": "uri",
                    "value": "https://example.test",
                    "relationship": "self",
                },
                "sources": [
                    {
                        "title": "Architecture",
                        "url": "https://docs.example.test/architecture",
                        "accessed": "2026-12-24",
                    },
                    {
                        "title": "Service status",
                        "url": "https://status.example.test/",
                        "accessed": "2026-12-24",
                    },
                ],
                "review_status": "pending_human_review",
            }]}), encoding="utf-8")

            with (
                patch.object(case_tools, "CASES_PATH", cases_path),
                patch.object(case_tools, "ORCID_INTAKE_PATH", intake_path),
            ):
                result = json.loads(case_tools.validate_orcid_intake())

        self.assertEqual(result["candidate_case_ids"], ["case-test"])
        self.assertEqual(result["candidate_count"], 1)
        self.assertEqual(result["review_status"], "pending_human_review")

    def test_orcid_intake_rejects_verified_cases(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            report_path = root / "case-report.md"
            report_path.write_text(
                "## Backend API Subdomain (Infrastructure)\n\n"
                "## Sources/References\n1. https://a.example.test\n2. https://b.example.test\n",
                encoding="utf-8",
            )
            case = {
                "id": "case-test",
                "title": "Test System",
                "url": "https://example.test",
                "focus": "Test focus",
                "report_path": str(report_path),
                "orcid_eligibility": "verified",
            }
            cases_path = root / "cases.json"
            cases_path.write_text(json.dumps({"cases": [case]}), encoding="utf-8")
            intake_path = root / "orcid-intake.json"
            intake_path.write_text(json.dumps({"candidates": [{
                "case_id": "case-test",
                "title": "Test System",
                "canonical_url": "https://example.test",
                "work_type": "software",
                "short_description": "Test focus",
                "external_identifier": {
                    "type": "uri",
                    "value": "https://example.test",
                    "relationship": "self",
                },
                "sources": [
                    {"title": "A", "url": "https://a.example.test", "accessed": "2026-12-24"},
                    {"title": "B", "url": "https://b.example.test", "accessed": "2026-12-24"},
                ],
                "review_status": "pending_human_review",
            }]}), encoding="utf-8")

            with (
                patch.object(case_tools, "CASES_PATH", cases_path),
                patch.object(case_tools, "ORCID_INTAKE_PATH", intake_path),
            ):
                with self.assertRaisesRegex(ValueError, "must remain unverified"):
                    case_tools.validate_orcid_intake()

    def test_report_validation_requires_two_distinct_citations_in_sources_section(self):
        with patch.object(case_tools, "CASES_PATH") as cases_path:
            cases_path.read_text.return_value = json.dumps({
                "cases": [{
                    "id": "test-case",
                    "report_path": str(ROOT / "tests" / "temporary-report.md"),
                }]
            })
            report_path = ROOT / "tests" / "temporary-report.md"
            report_path.write_text(
                "# Test\n\nhttps://outside.example/\n\n"
                "## Backend API Subdomain (Infrastructure)\n\n"
                "## Sources/References\n1. https://source.example/a\n"
                "2. https://source.example/a\n",
                encoding="utf-8",
            )
            try:
                result = json.loads(case_tools.validate_case_report("test-case"))
            finally:
                report_path.unlink()

        self.assertFalse(result["ready_for_complete"])
        self.assertEqual(result["https_citation_count"], 1)

    def test_public_audit_compares_one_snapshot_to_verified_titles(self):
        response_data = {"group": [{
            "work-summary": [{
                "title": {"title": {"value": "MyRizzume"}},
                "url": {"value": "https://myrizzume.me"},
            }]
        }]}

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return json.dumps(response_data).encode("utf-8")

        with patch.object(case_tools, "urlopen", return_value=FakeResponse()):
            result = json.loads(case_tools.audit_orcid_diff())

        self.assertEqual(result["verified_case_count"], 1)
        self.assertEqual(result["missing_verified_case_ids"], [])

    def test_invalid_public_snapshot_fails_closed(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return b"{}"

        with patch.object(case_tools, "urlopen", return_value=FakeResponse()):
            with self.assertRaisesRegex(RuntimeError, "valid group list"):
                case_tools._fetch_public_orcid_works()

    def test_publisher_adds_only_missing_verified_works(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            report_path = root / "case-report.md"
            report_path.write_text(
                "# Test Case\n\n## Backend API Subdomain (Infrastructure)\n\n"
                "## Sources/References\n1. https://source.example/a\n"
                "2. https://source.example/b\n",
                encoding="utf-8",
            )
            cases_path = root / "cases.json"
            cases_path.write_text(json.dumps({"cases": [
                {
                    "id": "already-published",
                    "title": "Already Published",
                    "url": "https://existing.example",
                    "status": "orcid_published",
                    "report_path": str(report_path),
                    "orcid_eligibility": "verified",
                    "focus": "Existing work",
                },
                {
                    "id": "new-verified",
                    "title": "New Verified Work",
                    "url": "https://new.example",
                    "status": "complete",
                    "report_path": str(report_path),
                    "orcid_eligibility": "verified",
                    "focus": "New work",
                },
                {
                    "id": "unverified",
                    "title": "Unverified Work",
                    "url": "https://unverified.example",
                    "status": "proposed",
                    "report_path": str(report_path),
                    "orcid_eligibility": "unverified",
                    "focus": "Not eligible",
                },
            ]}), encoding="utf-8")

            class FakeResponse:
                def __init__(self, body=b"", status=200, headers=None):
                    self.body = body
                    self.status = status
                    self.headers = headers or {}

                def __enter__(self):
                    return self

                def __exit__(self, *_args):
                    return False

                def read(self):
                    return self.body

            snapshot = {"group": [{
                "work-summary": [{
                    "title": {"title": {"value": "Already Published"}},
                    "url": {"value": "https://existing.example"},
                }]
            }]}
            with (
                patch.object(case_tools, "CASES_PATH", cases_path),
                patch.object(
                    case_tools,
                    "urlopen",
                    side_effect=[
                        FakeResponse(json.dumps(snapshot).encode("utf-8")),
                        FakeResponse(status=201, headers={"Location": "https://api.orcid.org/v3.0/works/123"}),
                    ],
                ) as open_url,
                patch.dict(os.environ, {
                    "ORCID_MEMBER_TOKEN": "test-token",
                    "ORCID_DEFAULT_VISIBILITY": "public",
                }),
            ):
                result = json.loads(case_tools.sync_verified_orcid_works())

        self.assertEqual([item["case_id"] for item in result["created"]], ["new-verified"])
        self.assertEqual([item["case_id"] for item in result["skipped"]], ["already-published"])
        write_request = open_url.call_args_list[1].args[0]
        self.assertEqual(write_request.get_method(), "POST")
        self.assertEqual(write_request.get_header("Authorization"), "Bearer test-token")
        payload = json.loads(write_request.data)
        self.assertEqual(payload["type"], "software")
        self.assertEqual(
            payload["external-ids"]["external-id"][0]["external-id-value"],
            "https://new.example",
        )

    def test_publisher_requires_visibility_confirmation_before_writing(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return b'{"group": []}'

        with (
            patch.object(case_tools, "urlopen", return_value=FakeResponse()) as open_url,
            patch.dict(os.environ, {"ORCID_DEFAULT_VISIBILITY": ""}),
        ):
            with self.assertRaisesRegex(RuntimeError, "default visibility"):
                case_tools.sync_verified_orcid_works()

        open_url.assert_called_once()

    def test_member_api_write_requires_explicit_confirmation(self):
        with self.assertRaises(PermissionError):
            case_tools.push_orcid_member("{}", "yes")

    def test_progression_updates_report_metadata_without_replacing_content(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "portfolio_orcid_mcp").mkdir()
            (root / "portfolio_orcid_mcp" / "exports").mkdir()
            (root / "research" / "case-studies" / "reports").mkdir(parents=True)
            shutil.copy(
                ROOT / "portfolio_orcid_mcp" / "case_tools.py",
                root / "portfolio_orcid_mcp" / "case_tools.py",
            )
            shutil.copy(
                ROOT / "research" / "case-studies" / "report-template.md",
                root / "research" / "case-studies" / "report-template.md",
            )
            case = {
                "id": "test-case",
                "title": "Test Case",
                "url": "https://example.test",
                "status": "proposed",
                "report_path": "research/case-studies/reports/test-case.md",
                "orcid_eligibility": "unverified",
                "focus": "Test focus",
                "next_action": "Record evidence",
            }
            cases_path = root / "research" / "case-studies" / "cases.json"
            cases_path.write_text(json.dumps({"cases": [case]}), encoding="utf-8")
            report_path = root / case["report_path"]
            report_path.write_text(
                "# Test Case\n\n- **Status:** proposed\n- **Last Updated:** 2026-01-01\n\n"
                "Preserve this content.\n\n## Backend API Subdomain (Infrastructure)\n\n"
                "## Sources/References\n1. https://a.example\n2. https://b.example\n",
                encoding="utf-8",
            )

            subprocess.run(
                ["bash", str(ROOT / "scripts" / "advance-case.sh"), "test-case", "complete"],
                cwd=root,
                check=True,
                capture_output=True,
                text=True,
            )

            updated_case = json.loads(cases_path.read_text(encoding="utf-8"))["cases"][0]
            updated_report = report_path.read_text(encoding="utf-8")
            self.assertEqual(updated_case["status"], "complete")
            self.assertIn("- **Status:** complete", updated_report)
            self.assertIn("Preserve this content.", updated_report)


if __name__ == "__main__":
    unittest.main()
