"""Workspace actions through the production app and its shared session state."""

from io import BytesIO
import unittest
from unittest.mock import patch

from docx import Document
from PIL import Image

from evaluate_career_repair import athlete_a_session
from journey_helpers import career_action, career_data, choose_behavior, click, component_action, go_to_enjoyment, journey_app


class WorkspaceTests(unittest.TestCase):
    def demo(self):
        app = journey_app(default_timeout=30)
        demo = athlete_a_session()
        for key, value in demo.items():
            app.session_state[key] = value
        app.session_state["athlete_background"] = demo["experience_profile"]["athlete_background"]
        app.session_state["education_profile"] = demo["experience_profile"]["education"]
        app.session_state["onboarding_stage"] = "careers"
        return app

    def workspace_action(self, app, kind, **fields):
        component_action(app, {"kind": kind, **fields})

    def test_existing_state_tasks_related_saves_and_revisit(self):
        app = self.demo()
        with patch("discovery.propose_careers", return_value=[]) as propose:
            app.run()
            initial = [role["code"] for role in career_data(app)["roles"]]
            anchor = initial[0]
            career_action(app, "interested", anchor)
            data = career_data(app)
            related = next(item["code"] for item in data["relatedCareers"][anchor] if item["code"] not in initial)
            self.workspace_action(app, "save-related", anchor=anchor, code=related)
            career_action(app, "save-next-play", anchor)
            career_action(app, "save-next-play", anchor)
            career_action(app, "workspace")
            self.assertEqual(career_data(app)["view"], "overview")
            self.workspace_action(app, "saved")
            saved = {role["code"]: role for role in career_data(app)["saved"]}
            self.assertTrue(saved[anchor]["group"])
            self.assertIsNone(saved[related]["group"])
            self.workspace_action(app, "revisit-career", id=saved[anchor]["id"])
            self.assertEqual(career_data(app)["focusCareer"], anchor)
            self.assertEqual([role["code"] for role in career_data(app)["roles"]], initial)
            career_action(app, "workspace")
            self.workspace_action(app, "saved")
            self.workspace_action(app, "remove-career", id=saved[related]["id"])
            self.assertEqual([item["code"] for item in career_data(app)["saved"]], [anchor])
            self.workspace_action(app, "actions")
            tasks = career_data(app)["tasks"]
            self.assertEqual(len(tasks), 1)
            self.assertEqual(tasks[0]["code"], anchor)
            self.workspace_action(app, "toggle-task", id=tasks[0]["id"])
            self.workspace_action(app, "add-task", text="Ask a mentor for feedback")
            user_task = next(task for task in career_data(app)["tasks"] if task["code"] is None)
            self.workspace_action(app, "remove-task", id=user_task["id"])
            self.workspace_action(app, "overview")
            self.assertEqual([item["count"] for item in career_data(app)["metrics"]], [3, 1, 1])
            self.workspace_action(app, "careers")
            self.assertEqual([role["code"] for role in career_data(app)["roles"]], initial)
            propose.assert_called_once()

    def test_edits_are_pending_until_review_and_are_not_resurrected(self):
        app = self.demo()
        from workspace_state import preserve_workspace_turns

        with patch("discovery.propose_careers", return_value=[]) as propose, patch(
            "discovery.extract_skill_evidence", return_value=[],
        ):
            app.run()
            originals = app.session_state.experience_profile["conversation"].copy()
            initial = [role["code"] for role in career_data(app)["roles"]]
            career_action(app, "workspace")
            self.workspace_action(app, "experiences")
            old = next(item for item in career_data(app)["experiences"]
                       if item["text"] == next(iter(career_data(app)["skills"]))["quote"])
            self.workspace_action(app, "edit-experience", id=old["id"], category="Athletic",
                                  text="I measured performance and reported results after practice.")
            self.workspace_action(app, "add-experience", category="Academic", text="I analyzed survey data in class.")
            self.workspace_action(app, "add-experience", category="Professional", text="I coordinated work schedules.")
            self.workspace_action(app, "add-experience", category="Other", text="I volunteered at a local event.")
            other = next(item for item in career_data(app)["experiences"] if item["category"] == "Other")
            self.workspace_action(app, "remove-experience", id=other["id"])
            self.assertNotIn(old["text"], [item["quote"] for item in career_data(app)["skills"]])
            merged = preserve_workspace_turns(app.session_state.experience_profile, originals)
            self.assertNotIn(old["text"], [item["content"] for item in merged])
            self.workspace_action(app, "careers")
            self.assertTrue(career_data(app)["workspacePending"])
            self.assertEqual([role["code"] for role in career_data(app)["roles"]], initial)
            propose.assert_called_once()
            career_action(app, "refresh")
            click(app, "Refresh recommendations")
            self.assertFalse(career_data(app)["workspacePending"])
            self.assertEqual(propose.call_count, 2)
            self.assertIn("I analyzed survey data in class.", propose.call_args.args[1]["academic_evidence"])
            self.assertIn("I coordinated work schedules.", propose.call_args.args[1]["other_experience"])
            self.assertNotIn(old["text"], propose.call_args.args[1]["confirmed"].values())

    def test_landing_identity_photo_and_resume_import(self):
        app = journey_app(landing=True, default_timeout=30).run()
        component_action(app, "profile")
        self.assertIsNone(career_data(app)["image"])
        self.assertEqual(career_data(app)["athlete"]["initials"], "NP")
        self.workspace_action(app, "identity")
        app.text_input(key="workspace_identity_name").set_value("Taylor Morgan").run()
        app.multiselect(key="athlete_sports").set_value(["Rowing"]).run()
        photo = BytesIO()
        Image.new("RGB", (60, 72), color="blue").save(photo, "PNG")
        next(widget for widget in app.get("file_uploader") if widget.label == "Profile photo (optional)").upload(
            "portrait.png", photo.getvalue(),
        ).run()
        click(app, "Done editing")
        payload = career_data(app)
        self.assertEqual(payload["athlete"]["initials"], "TM")
        self.assertEqual(payload["athlete"]["sport"], "Rowing")
        self.assertTrue(payload["image"].startswith("data:image/jpeg;base64,"))
        self.workspace_action(app, "experiences")
        self.workspace_action(app, "resume")
        resume = Document()
        quote = "I organized schedules for the volunteer crew."
        resume.add_paragraph(quote)
        document = BytesIO()
        resume.save(document)
        next(widget for widget in app.get("file_uploader") if widget.label == "Upload a résumé").upload(
            "resume.docx", document.getvalue(),
        ).run()
        with patch("experiences.suggest_resume_experiences", return_value=[{"quote": quote}]):
            click(app, "Find experiences in my résumé")
        next(item for item in app.checkbox if item.label == quote).check().run()
        click(app, "Add selected experiences")
        self.assertTrue(any(item["text"] == quote and item["category"] == "Professional"
                            for item in career_data(app)["experiences"]))

    def test_guided_experience_returns_to_workspace(self):
        app = journey_app(landing=True, default_timeout=30).run()
        component_action(app, "profile")
        self.workspace_action(app, "experiences")
        text = "I wrote a lab report."
        self.workspace_action(app, "add-experience", category="Academic", text=text)
        self.workspace_action(app, "guided-experience")
        choose_behavior(app, "Explaining techniques")
        go_to_enjoyment(app)
        click(app, "Save athletic experience")
        self.assertEqual(career_data(app)["view"], "experiences")
        self.assertTrue(any(row["text"] == text for row in career_data(app)["experiences"]))
        self.assertTrue(any(row["category"] == "Athletic" for row in career_data(app)["experiences"]))
