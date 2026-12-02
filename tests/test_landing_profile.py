"""Regression coverage for the integrated landing and native Stage 1 fields."""

import os
import unittest
from io import BytesIO
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from journey_helpers import career_data, click, component_action, finish_athletics, journey_app
from test_discovery_flow import resume_bytes

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

from athlete_profile import SPORTS
from learning_profile import LEVELS
from onboarding import EXPERIENCE_CATEGORIES
from profile_skills import skill_catalog


def text_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(width=250, height=250)
    name = NameObject
    page[name("/Resources")] = DictionaryObject({
        name("/Font"): DictionaryObject({
            name("/F1"): DictionaryObject({
                name("/Type"): name("/Font"), name("/Subtype"): name("/Type1"),
                name("/BaseFont"): name("/Helvetica"),
            }),
        }),
    })
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 10 50 Td (I coordinated a volunteer shift.) Tj ET")
    page.replace_contents(content)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class LandingProfileTests(unittest.TestCase):
    def start(self):
        app = journey_app(landing=True, default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertTrue(career_data(app)["integrated"])
        self.assertEqual(app.get("bidi_component")[0].proto.html_content.count("data-launch"), 3)
        component_action(app, "start")
        self.assertEqual(app.session_state.onboarding_stage, "starting_point")
        return app

    def test_profile_options_and_values_survive_home_and_reach_stage_four(self):
        app = self.start()
        sport = app.multiselect(key="athlete_sports")
        self.assertEqual(sport.options, [*SPORTS, "Other"])
        sport.set_value(["Volleyball", "Other", "Ultimate frisbee"]).run()
        self.assertEqual(app.selectbox(key="athlete_level").options, [
            "College varsity", "College club", "Recreational or intramural", "High school",
            "Professional or national", "Other",
        ])
        app.selectbox(key="athlete_level").set_value("College club").run()
        self.assertEqual(app.selectbox(key="athlete_status").options, [
            "Currently competing", "Previously competed", "Taking a break",
        ])
        app.selectbox(key="athlete_status").set_value("Taking a break").run()
        years = app.number_input(key="athlete_years")
        self.assertEqual((years.min, years.max), (0, 80))
        years.set_value(5).run()

        completed = app.selectbox(key="education_completed")
        self.assertEqual(completed.options, list(LEVELS))
        completed.set_value("High school diploma").run()
        pursuing = app.selectbox(key="education_in_progress")
        self.assertEqual(pursuing.options, [*LEVELS, "Not currently enrolled"])
        pursuing.set_value("Bachelor’s degree").run()
        app.text_input(key="education_field").set_value("Communications").run()
        skills = app.multiselect(key="education_reported_skills")
        self.assertEqual(skills.options, list(skill_catalog()[0]))
        skills.set_value(["Active Listening", "Interview planning"]).run()
        quote = "I prepared interview questions and revised them after a trial interview."
        app.text_input(key="education_project").set_value(quote).run()
        experience = app.multiselect(key="athlete_extra_categories")
        self.assertEqual(experience.options, list(EXPERIENCE_CATEGORIES))
        categories = ["Work & internships", "Leadership & service"]
        experience.set_value(categories).run()

        for label in ("Exit discovery", "Back to home"):
            click(app, label)
            self.assertTrue(career_data(app)["integrated"])
            component_action(app, "start")
            self.assertEqual(app.multiselect(key="athlete_sports").value,
                             ["Volleyball", "Other", "Ultimate frisbee"])
            self.assertEqual(app.multiselect(key="education_reported_skills").value,
                             ["Active Listening", "Interview planning"])
            self.assertEqual(app.multiselect(key="athlete_extra_categories").value, categories)
            self.assertEqual(app.text_input(key="education_project").value, quote)

        click(app, "Continue")
        click(app, "Back")
        self.assertEqual(app.number_input(key="athlete_years").value, 5)
        click(app, "Continue")
        finish_athletics(app)
        profile = app.session_state.experience_profile
        self.assertEqual(profile["additional_categories"], categories)
        self.assertEqual(profile["athlete_background"], {
            "sports": ["Volleyball", "Other", "Ultimate frisbee"],
            "level": "College club", "status": "Taking a break", "years": 5,
        })
        self.assertEqual(profile["education"]["completed"], "High school diploma")
        self.assertEqual(profile["education"]["in_progress"], "Bachelor’s degree")
        self.assertEqual(profile["education"]["field"], "Communications")
        self.assertEqual(profile["education"]["reported_skills"], ["Active Listening", "Interview planning"])
        with patch("discovery.extract_skill_evidence", return_value=[]) as extract:
            click(app, "Review skills")
        self.assertIn("Interview planning", " ".join(item.value for item in app.text))
        self.assertIn({"role": "user", "content": quote, "source": "reported_education"},
                      extract.call_args.kwargs["conversation"])

    def test_pdf_and_docx_are_parsed_and_preserved_without_a_mounted_uploader(self):
        for title, data, quote in (
            ("resume.pdf", text_pdf(), "I coordinated a volunteer shift."),
            ("resume.docx", resume_bytes("I organized a campus project."), "I organized a campus project."),
        ):
            with self.subTest(title=title):
                app = self.start()
                app.get("file_uploader")[0].upload(title, data).run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state.resume_text, quote)
                click(app, "Back to home")
                component_action(app, "start")
                self.assertEqual(app.session_state.resume_text, quote)
                click(app, "Continue")
                for _ in range(4):
                    click(app, "Skip category")
                with patch("experiences.suggest_resume_experiences", return_value=[]) as suggest:
                    click(app, "Find experiences in my résumé")
                self.assertEqual(suggest.call_args.args[0], quote)

    def test_empty_profile_completes_the_journey(self):
        app = self.start()
        with patch("agent._request_json") as api:
            click(app, "Continue")
            finish_athletics(app)
            click(app, "Review skills")
            click(app, "Discover careers")
        api.assert_not_called()
        self.assertEqual(app.session_state.experience_profile["additional_categories"], [])
        self.assertIsNone(app.session_state.experience_profile["education"]["completed"])
        self.assertEqual(app.session_state.onboarding_stage, "careers")
        self.assertEqual(career_data(app)["roles"], [])
