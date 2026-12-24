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
