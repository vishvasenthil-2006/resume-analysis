import io
import os
import tempfile
import unittest
from unittest.mock import patch
from werkzeug.datastructures import FileStorage
from werkzeug.security import generate_password_hash

import app as flask_app
from services.analyzer import analyze_resume
from services.extractor import (
    allowed_file,
    extract_text_from_docx,
    extract_text_from_pdf,
    save_and_extract_resume,
)
from services.matcher import match_resume_to_job
from services.scorer import calculate_resume_score
from services.suggestions import generate_suggestions


class TestServices(unittest.TestCase):
    def test_sample_pdf_and_docx_extraction(self):
        pdf_text = extract_text_from_pdf("sample_data/sample_resume.pdf")
        docx_text = extract_text_from_docx("sample_data/sample_resume.docx")
        self.assertIn("Arjun Kumar", pdf_text)
        self.assertIn("arjun.kumar@example.com", pdf_text)
        self.assertIn("Arjun Kumar", docx_text)
        self.assertIn("Python", docx_text)

    def test_file_validation_and_rejection(self):
        self.assertTrue(allowed_file("resume.pdf"))
        self.assertTrue(allowed_file("resume.DOCX"))
        self.assertFalse(allowed_file("resume.txt"))

        with tempfile.TemporaryDirectory() as tmpdir:
            bad_ext = FileStorage(stream=io.BytesIO(b"hello"), filename="bad.txt")
            with self.assertRaises(ValueError):
                save_and_extract_resume(bad_ext, tmpdir)

            empty_pdf = FileStorage(stream=io.BytesIO(b""), filename="empty.pdf")
            with self.assertRaises(ValueError):
                save_and_extract_resume(empty_pdf, tmpdir)

            oversized = FileStorage(
                stream=io.BytesIO(b"a" * (5 * 1024 * 1024 + 1)),
                filename="big.pdf",
            )
            with self.assertRaises(ValueError):
                save_and_extract_resume(oversized, tmpdir)

    def test_analysis_scoring_matching_and_suggestions(self):
        text = extract_text_from_docx("sample_data/sample_resume.docx")
        analysis = analyze_resume(text)
        self.assertEqual(analysis["candidate_name"], "Arjun Kumar")
        self.assertEqual(analysis["candidate_email"], "arjun.kumar@example.com")
        self.assertIn("python", analysis["technical_skills"])
        self.assertIn("flask", analysis["technical_skills"])
        self.assertIn("communication", analysis["soft_skills"])
        self.assertNotEqual(analysis["education_text"], "Not found")
        self.assertNotEqual(analysis["experience_text"], "Not found")
        self.assertNotEqual(analysis["projects_text"], "Not found")
        self.assertNotEqual(analysis["certifications_text"], "Not found")

        job_text = (
            "Looking for a Python Flask MySQL developer with Git, Docker, "
            "and unit testing experience. Communication and teamwork required."
        )
        match_data = match_resume_to_job(
            text, job_text, analysis["technical_skills"], analysis["soft_skills"]
        )
        self.assertGreater(match_data["match_percentage"], 0)
        self.assertIn("python", match_data["matched_skills"])
        self.assertIn("docker", match_data["missing_skills"])

        scores = calculate_resume_score(analysis, match_data["match_percentage"])
        self.assertGreaterEqual(scores["total_score"], 0)
        self.assertLessEqual(scores["total_score"], 100)

        suggestions = generate_suggestions(text, analysis, match_data)
        self.assertTrue(any("docker" in s.lower() for s in suggestions))
        self.assertTrue(any("formatting tip" in s.lower() for s in suggestions))

    def test_srs_worked_scoring_example(self):
        # SRS worked example: 7 tech skills, 3 soft skills => 27; education => 15;
        # 2 exp lines => 10; 2 project lines => 10; match 46.5% => 9; total => 71
        sample_analysis = {
            "technical_skills": ["s1", "s2", "s3", "s4", "s5", "s6", "s7"],
            "soft_skills": ["a", "b", "c"],
            "education_text": "B.E. Computer Science",
            "experience_text": "Line 1\nLine 2",
            "projects_text": "Proj 1\nProj 2",
        }
        scores = calculate_resume_score(sample_analysis, 46.5)
        self.assertEqual(scores["skills_score"], 27)
        self.assertEqual(scores["education_score"], 15)
        self.assertEqual(scores["experience_score"], 10)
        self.assertEqual(scores["projects_score"], 10)
        self.assertEqual(scores["relevance_score"], 9)
        self.assertEqual(scores["total_score"], 71)

    def test_not_found_fallback(self):
        minimal = analyze_resume("Just some random text without headings or email")
        self.assertEqual(minimal["candidate_email"], "Not found")
        self.assertEqual(minimal["education_text"], "Not found")
        self.assertEqual(minimal["experience_text"], "Not found")


class TestFlaskRoutes(unittest.TestCase):
    def setUp(self):
        flask_app.app.config["TESTING"] = True
        self.client = flask_app.app.test_client()

    def _set_session(self, user_id=1, name="Test User", role="user"):
        with self.client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["user_name"] = name
            sess["user_role"] = role
            sess["csrf_token"] = "test-csrf-token"

    def test_public_and_protected_redirects(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)

        resp = self.client.get("/dashboard")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.location)

    def test_csrf_protection_blocks_missing_token(self):
        resp = self.client.post("/login", data={"email": "a@b.com", "password": "password123"})
        self.assertEqual(resp.status_code, 403)

    @patch("app.execute_query")
    @patch("app.query_one")
    def test_register_and_login(self, mock_query_one, mock_execute):
        self._set_session()
        with self.client.session_transaction() as sess:
            sess.pop("user_id", None)

        # Duplicate email rejected
        mock_query_one.return_value = {"id": 99}
        resp = self.client.post(
            "/register",
            data={
                "csrf_token": "test-csrf-token",
                "name": "Alice",
                "email": "alice@example.com",
                "password": "password123",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"already registered", resp.data)

        # Valid registration
        mock_query_one.return_value = None
        resp = self.client.post(
            "/register",
            data={
                "csrf_token": "test-csrf-token",
                "name": "Alice",
                "email": "alice@example.com",
                "password": "password123",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.location)
        mock_execute.assert_called_once()

        # Valid login
        mock_query_one.return_value = {
            "id": 1,
            "name": "Alice",
            "email": "alice@example.com",
            "password_hash": generate_password_hash("password123"),
            "role": "user",
        }
        resp = self.client.post(
            "/login",
            data={
                "csrf_token": "test-csrf-token",
                "email": "alice@example.com",
                "password": "password123",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/dashboard", resp.location)

    @patch("app.query_all")
    @patch("app.query_one")
    def test_admin_access_control(self, mock_query_one, mock_query_all):
        self._set_session(user_id=2, role="user")
        resp = self.client.get("/admin")
        self.assertEqual(resp.status_code, 403)

        self._set_session(user_id=1, role="admin")
        mock_query_one.return_value = {"cnt": 3}
        mock_query_all.return_value = []
        resp = self.client.get("/admin")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Administrator Dashboard", resp.data)

    @patch("app.query_all")
    @patch("app.query_one")
    def test_ownership_check_and_report_download(self, mock_query_one, mock_query_all):
        self._set_session(user_id=2, role="user")
        mock_query_one.return_value = {
            "id": 10,
            "user_id": 999,  # Belongs to someone else
            "original_filename": "other.pdf",
            "job_title": "Dev",
            "created_at": "2026-12-29",
            "candidate_name": "Other",
            "candidate_email": "o@example.com",
            "technical_skills": "python",
            "soft_skills": "teamwork",
            "skills_score": 10,
            "education_score": 15,
            "experience_score": 10,
            "projects_score": 10,
            "relevance_score": 10,
            "total_score": 55,
            "match_percentage": 50.0,
            "suggestions": "Tip 1",
        }
        resp = self.client.get("/result/10")
        self.assertEqual(resp.status_code, 404)

        # Owner can download report
        mock_query_one.return_value["user_id"] = 2
        mock_query_all.return_value = [{"skill_name": "python", "status": "matched"}]
        resp = self.client.get("/report/10")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/plain", resp.content_type)
        self.assertIn(b"AI RESUME ANALYSIS & JOB MATCHING REPORT", resp.data)

    def test_cpp_and_csharp_do_not_falsely_match_c(self):
        analysis = analyze_resume("Skills: C++, C#, Python")
        self.assertIn("c++", analysis["technical_skills"])
        self.assertIn("c#", analysis["technical_skills"])
        self.assertNotIn("c", analysis["technical_skills"])

    @patch("app.query_one")
    def test_compare_history_rejects_duplicate_and_compares_two(self, mock_query_one):
        self._set_session(user_id=2, role="user")

        # Duplicate IDs rejected
        resp = self.client.post(
            "/history/compare",
            data={"csrf_token": "test-csrf-token", "analysis_ids": ["5", "5"]},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"two different analyses", resp.data)

        # Two distinct analyses compared
        mock_query_one.side_effect = [
            {
                "id": 1, "user_id": 2, "original_filename": "v1.pdf", "job_title": "Dev",
                "created_at": "2026-12-28 10:00:00", "total_score": 60, "match_percentage": 40.0,
                "skills_score": 20, "education_score": 15, "experience_score": 10,
                "projects_score": 10, "relevance_score": 5,
            },
            {
                "id": 2, "user_id": 2, "original_filename": "v2.pdf", "job_title": "Dev",
                "created_at": "2026-12-29 10:00:00", "total_score": 78, "match_percentage": 65.5,
                "skills_score": 25, "education_score": 15, "experience_score": 15,
                "projects_score": 10, "relevance_score": 13,
            },
        ]
        resp = self.client.post(
            "/history/compare",
            data={"csrf_token": "test-csrf-token", "analysis_ids": ["1", "2"]},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"+18 points", resp.data)
        self.assertIn(b"+25.5%", resp.data)

    @patch("app.execute_query")
    def test_profile_update_and_logout(self, mock_execute):
        self._set_session(user_id=2, name="Old Name", role="user")

        # Short password rejected
        resp = self.client.post(
            "/profile",
            data={
                "csrf_token": "test-csrf-token",
                "name": "New Name",
                "phone": "1234567890",
                "new_password": "short",
            },
            follow_redirects=True,
        )
        self.assertIn(b"at least 8 characters", resp.data)

        # Valid update
        resp = self.client.post(
            "/profile",
            data={
                "csrf_token": "test-csrf-token",
                "name": "New Name",
                "phone": "1234567890",
                "new_password": "",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Profile updated successfully", resp.data)
        mock_execute.assert_called_once()

        # Logout clears session
        resp = self.client.post("/logout", data={"csrf_token": "test-csrf-token"})
        self.assertEqual(resp.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertNotIn("user_id", sess)


if __name__ == "__main__":
    unittest.main()
