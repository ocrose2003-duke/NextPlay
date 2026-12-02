import json
import os
import unittest
from unittest.mock import patch


from journey_helpers import career_action, choose_behavior, click as click_button, finish_athletics, go_to_category, journey_app, tiles

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import agent
from athletic_library import CATEGORY_LABELS, CATEGORIES, FOLLOWUP_BUDGET, LIBRARY, athletic_records, evidence_turns, guided_branches, select_branches
from evaluate_athletic_discovery import PERSONAS, evaluate


def proposal(skill, evidence, extra=()):
    return {
        "skill": skill, "evidence": evidence, "support": "demonstrated",
        "reason": "Connect the specific reported action to this capability.",
        "supporting_evidence": list(extra),
    }


class AthleticDiscoveryTests(unittest.TestCase):
    def test_previous_followup_wording_is_preserved_when_reopened(self):
        app = journey_app(default_timeout=20).run()
        click_button(app, "Continue")
        behavior = "Analyzing game film"
        old_answer = "Tracked performance across games"
        journey = app.session_state.athletic_evidence
        journey["responses"] = {behavior: {"asked": True, "choices": [old_answer]}}
        choose_behavior(app, behavior)
        self.assertEqual(tiles(app, "athletic_branch_0").value, [old_answer])
        finish_athletics(app)
        record = app.session_state.experience_profile["athletic_records"][0]
        self.assertEqual(record["selected_actions"], [old_answer])

    def test_six_personas_produce_distinct_action_records(self):
        results = evaluate()
        signatures = set()
        for profile in results["personas"]:
            with self.subTest(profile=profile["persona"]):
                actions = {action for item in profile["updated_evidence"] for action in item["selected_actions"]}
                signatures.add(frozenset(actions))
                self.assertLessEqual(profile["questions_offered"], 4)
                if profile["persona"] == "Minimal evidence":
                    self.assertFalse(actions)
                    self.assertTrue(profile["updated_evidence"][0]["uncertainty"])
                else:
                    self.assertGreaterEqual(len(actions), 2)
        self.assertEqual(len(signatures), 6)
        self.assertLess(results["profile_pairs_sharing_at_least_one_evidence_label"]["updated"],
                        results["profile_pairs_sharing_at_least_one_evidence_label"]["previous"])

    def test_branch_selection_caps_and_avoids_redundancy(self):
        self.assertNotEqual(select_branches(["Analyzing game film"]), select_branches(["Giving feedback"]))
        self.assertEqual(select_branches(["Analyzing game film", "Studying opponents"]), ["Analyzing game film"])
        self.assertEqual(len(select_branches(LIBRARY)), 4)
        covered = set()
        for label in select_branches(LIBRARY):
            facets = set(LIBRARY[label].facets)
            self.assertTrue(facets - covered)
            covered.update(facets)

    def test_same_behavior_preserves_different_contributions(self):
        film = "Analyzing game film"
        responses = [LIBRARY[film].options[index] for index in (0, 2, 3)]
        transcripts = [
            evidence_turns(athletic_records([film], {film: {"choices": [action], "asked": True}}))
            for action in responses
        ]
        self.assertEqual({turns[0]["content"] for turns in transcripts}, {film})
        self.assertEqual([turns[1]["content"] for turns in transcripts], responses)
        self.assertTrue(all(len(turns) == 2 for turns in transcripts))

    def test_many_to_many_validation_and_conservative_fallback(self):
        picks = PERSONAS[0][2]
        records = athletic_records(picks, {
            label: {"choices": actions, "asked": True} for label, actions in picks.items()
        })
        turns = evidence_turns(records)
        observed, recommended = picks["Analyzing game film"]
        skill_names = ["Monitoring", "Critical Thinking", "Judgment and Decision Making",
                       "Programming", "Management of Personnel Resources", "Complex Problem Solving"]
        with patch.object(agent, "_request_json", return_value={"skills": [
            proposal("Monitoring", observed),
            proposal("Critical Thinking", observed, [recommended, "fabricated action"]),
            proposal("Judgment and Decision Making", recommended),
            proposal("Programming", observed),
            proposal("Management of Personnel Resources", recommended),
            proposal("Complex Problem Solving", recommended),
            proposal("Not O*NET", recommended),
        ]}):
            result = agent.extract_skill_evidence("", skill_names, conversation=turns, include_reason=True)
        self.assertEqual([item["skill"] for item in result], skill_names[:3])
        self.assertEqual(result[1]["supporting_evidence"], [recommended])
        self.assertEqual(result[0]["evidence"], result[1]["evidence"])
        with patch.object(agent, "_request_json", return_value={"skills": [
            proposal("Monitoring", "Analyzing game film"),
            proposal("Critical Thinking", "I " + observed),
            proposal("Judgment and Decision Making", "Studying opponents"),
        ]}):
            self.assertEqual(agent.extract_skill_evidence("", skill_names, conversation=turns, include_reason=True), [])

    def test_click_only_navigation_and_skill_review(self):
        observed, recommended = PERSONAS[0][2]["Analyzing game film"]
        with patch.object(agent, "_request_json", return_value={"skills": [
            proposal("Monitoring", observed), proposal("Judgment and Decision Making", recommended, [observed])
        ]}) as api:
            app = journey_app(default_timeout=20).run()

            def click(label):
                next(button for button in app.button if button.label == label).click().run()
                self.assertFalse(app.exception)

            click("Continue")
            film = "Analyzing game film"
            growth = "Balancing commitments"
            choose_behavior(app, film, [observed, recommended])
            choose_behavior(app, growth)
            go_to_category(app, 0)
            self.assertTrue(tiles(app, "athletic_group_0").value)
            self.assertEqual(tiles(app, "athletic_group_0").value, [film])
            self.assertEqual(tiles(app, f"athletic_branch_{list(LIBRARY).index(film)}").value, [observed, recommended])
            finish_athletics(app)
            records = app.session_state.experience_profile["athletic_records"]
            self.assertEqual(records[0]["selected_actions"], [observed, recommended])
            self.assertTrue(records[1]["uncertainty"])
            api.assert_not_called()
            tiles(app, "drivers_interests").set_value(["Analyzing data"]).run()
            click("Review skills")
            payload = json.loads(api.call_args.args[1])
            self.assertTrue(any(turn["content"] == observed and turn["source"] == "athletic_followup_option"
                                for turn in payload))
            self.assertTrue(any(f"Selected action: {observed}" in item.value for item in app.text))
            app.radio[0].set_value("Reject").run()
            app.radio[1].set_value("Confirm").run()
            with patch("career_reasoning.reason_about_careers", return_value={"recommendations": []}):
                click("Discover careers")
            self.assertEqual(app.session_state.confirmed_skills, ["Judgment and Decision Making"])
            career_action(app, "review")
            for _ in range(2):
                click("Back")
            go_to_category(app, 0)
            tiles(app, "athletic_group_0").set_value([]).run()
            finish_athletics(app)
            click("Review skills")
            self.assertFalse(app.session_state.confirmed_skills)
            self.assertFalse(app.session_state.active_skill_evidence)
            api.assert_called_once()

    def test_broad_choice_can_skip_without_model_call(self):
        with patch.object(agent, "_request_json") as api:
            app = journey_app(default_timeout=20).run()

            def click(label):
                next(button for button in app.button if button.label == label).click().run()
                self.assertFalse(app.exception)

            click("Continue")
            choose_behavior(app, "Taking initiative")
            finish_athletics(app)
            click("Review skills")
            self.assertEqual(app.session_state.confirmed_skills, [])
            click("Discover careers")
            api.assert_not_called()

    def test_full_guided_sequence_budget_and_removal(self):
        choices = ("Analyzing game film", "Resolving disagreements", "Organizing extra practice",
                   "Tracking progress", "Making quick decisions")
        with patch.object(agent, "_request_json") as api:
            app = journey_app(default_timeout=25).run()
            next(button for button in app.button if button.label == "Continue").click().run()
            for index, label in enumerate(choices):
                self.assertEqual(app.subheader[0].value, CATEGORY_LABELS[CATEGORIES[index]])
                choose_behavior(app, label)
                if index != 3:
                    branch = tiles(app, f"athletic_branch_{list(LIBRARY).index(label)}")
                    branch.set_value([LIBRARY[label].options[0]]).run()
                if index < 4:
                    go_to_category(app, index + 1)
            plan = app.session_state.athletic_evidence["branch_plan"]
            self.assertEqual(sum(map(len, plan.values())), FOLLOWUP_BUDGET)
            self.assertIn(CATEGORIES[-1], plan)
            go_to_category(app, 0)
            tiles(app, "athletic_group_0").set_value([]).run()
            self.assertNotIn(choices[0], app.session_state.athletic_evidence["responses"])
            finish_athletics(app)
            records = app.session_state.experience_profile["athletic_records"]
            self.assertNotIn(choices[0], {record["behavior"] for record in records})
            self.assertTrue(records[-1]["selected_actions"])
            api.assert_not_called()

    def test_inline_question_tracks_selections_and_discards_deselected_evidence(self):
        app = journey_app(default_timeout=20).run()
        click_button(app, "Continue")
        film, alternate = "Analyzing game film", "Studying opponents"
        alternate_key = f"athletic_branch_{list(LIBRARY).index(alternate)}"
        self.assertEqual([item.key for item in app.get("pills")], ["athletic_group_0"])

        tiles(app, "athletic_group_0").set_value([alternate]).run()
        self.assertTrue(tiles(app, alternate_key))
        self.assertEqual(app.session_state.athletic_evidence["branch_plan"][CATEGORIES[0]], [alternate])
        tiles(app, "athletic_group_0").set_value([alternate, film]).run()
        self.assertEqual([item.key for item in app.get("pills")], ["athletic_group_0", alternate_key])
        tiles(app, "athletic_group_0").set_value([film]).run()
        self.assertEqual([item.key for item in app.get("pills")], ["athletic_group_0", "athletic_branch_0"])
        answer = LIBRARY[film].options[0]
        tiles(app, "athletic_branch_0").set_value([answer]).run()
        click_button(app, "Continue")
        click_button(app, "Back")
        self.assertEqual(tiles(app, "athletic_branch_0").value, [answer])

        tiles(app, "athletic_group_0").set_value([alternate]).run()
        self.assertNotIn(film, app.session_state.athletic_evidence["responses"])
        self.assertTrue(tiles(app, alternate_key))
        tiles(app, "athletic_group_0").set_value([]).run()
        self.assertEqual([item.key for item in app.get("pills")], ["athletic_group_0"])
        tiles(app, "athletic_group_0").set_value([film]).run()
        self.assertFalse(tiles(app, "athletic_branch_0").value)
        click_button(app, "Skip category")
        self.assertFalse(app.session_state.athletic_evidence["selections"][CATEGORIES[0]])

    def test_new_candidates_have_order_independent_priority_with_the_same_saved_questions(self):
        film, opponents, testing = "Analyzing game film", "Studying opponents", "Testing new approaches"
        priorities = []
        for order in ((film, opponents, testing), (film, testing, opponents)):
            app = journey_app().run()
            click_button(app, "Continue")
            tiles(app, "athletic_group_0").set_value([film]).run()
            tiles(app, "athletic_group_0").set_value(list(order)).run()
            priorities.append([widget.key for widget in app.get("pills") if "athletic_branch_" in widget.key])
        self.assertEqual(priorities[0], priorities[1])
        self.assertEqual(priorities[0], [f"athletic_branch_{list(LIBRARY).index(label)}" for label in (film, testing)])

    def test_presented_questions_survive_additions_and_navigation_in_all_dimensions(self):
        triples = (
            ("Analyzing game film", "Adjusting tactics", "Testing new approaches"),
            ("Giving feedback", "Resolving disagreements", "Coordinating teammates"),
            ("Mentoring teammates", "Taking initiative", "Supporting teammates"),
            ("Setting training goals", "Learning new techniques", "Tracking progress"),
            ("Managing preparation", "Learning from mistakes", "Following a detailed game plan"),
        )
        for step, (first, second, third) in enumerate(triples):
            with self.subTest(category=CATEGORIES[step]):
                app = journey_app().run()
                click_button(app, "Continue")
                go_to_category(app, step)
                group = f"athletic_group_{step}"
                first_key, second_key = (f"athletic_branch_{list(LIBRARY).index(label)}"
                                         for label in (first, second))
                for count in (1, 2, 3):
                    tiles(app, group).set_value(list((first, second, third)[:count])).run()
                    self.assertFalse(app.exception)
                    expected = [first] if count == 1 else [first, second]
                    plan = app.session_state.athletic_evidence["branch_plan"][CATEGORIES[step]]
                    self.assertEqual(plan[:count if count < 3 else 2], expected)
                self.assertEqual(tiles(app, first_key).value, [])
                self.assertEqual(tiles(app, second_key).value, [])
                answer = LIBRARY[first].options[0]
                tiles(app, first_key).set_value([answer]).run()
                index = list(LIBRARY).index(second)
                app.button(key=f"stage2_skip_followup_{index}").click().run()
                click_button(app, "Continue")
                click_button(app, "Back")
                self.assertEqual(tiles(app, first_key).value, [answer])
                self.assertEqual(app.button(key=f"stage2_reopen_{index}").label, "Reopen follow-up")
                tiles(app, group).set_value([first, second]).run()
                self.assertEqual(tiles(app, first_key).value, [answer])
                self.assertTrue(app.session_state.athletic_evidence["responses"][second]["skipped"])

    def test_budget_and_unanswered_questions_survive_return_from_careers(self):
        app = journey_app(default_timeout=25).run()
        click_button(app, "Continue")
        film, tactics = "Analyzing game film", "Adjusting tactics"
        tiles(app, "athletic_group_0").set_value([film, tactics]).run()
        answer = LIBRARY[film].options[0]
        tiles(app, "athletic_branch_0").set_value([answer]).run()
        choose_behavior(app, "Giving feedback")
        choose_behavior(app, "Learning from mistakes")
        plan = app.session_state.athletic_evidence["branch_plan"]
        self.assertEqual(sum(map(len, plan.values())), FOLLOWUP_BUDGET)

        go_to_category(app, 0)
        tiles(app, "athletic_group_0").set_value([film, tactics, "Testing new approaches"]).run()
        self.assertEqual(plan[CATEGORIES[0]], [film, tactics])
        app.run()
        self.assertEqual(tiles(app, "athletic_branch_0").value, [answer])
        finish_athletics(app)
        with patch("discovery.extract_skill_evidence", return_value=[]):
            click_button(app, "Review skills")
            click_button(app, "Discover careers")
            career_action(app, "review")
        click_button(app, "Back")
        click_button(app, "Back")
        self.assertTrue(app.session_state.athletic_evidence["show_enjoyment"])
        go_to_category(app, 0)
        self.assertEqual(sum(map(len, plan.values())), FOLLOWUP_BUDGET)
        self.assertEqual(tiles(app, "athletic_branch_0").value, [answer])
        self.assertEqual(tiles(app, "athletic_branch_2").value, [])
        turns = app.session_state.experience_profile["conversation"]
        actions = [turn for turn in turns if turn["source"] == "athletic_followup_option"]
        self.assertEqual([(turn["behavior"], turn["answer_id"]) for turn in actions],
                         [(film, LIBRARY[film].answers[0].id)])

    def test_additions_and_independent_skips_preserve_unrelated_answers(self):
        app = journey_app().run()
        click_button(app, "Continue")
        film, testing = "Analyzing game film", "Testing new approaches"
        film_key, testing_key = (f"athletic_branch_{list(LIBRARY).index(label)}" for label in (film, testing))
        choose_behavior(app, film, [LIBRARY[film].options[0]])
        tiles(app, "athletic_group_0").set_value([film, testing]).run()
        self.assertEqual(tiles(app, film_key).value, [LIBRARY[film].options[0]])
        tiles(app, testing_key).set_value([LIBRARY[testing].options[0]]).run()
        app.button(key="stage2_skip_followup_0").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.athletic_evidence["step"], 0)
        self.assertEqual(tiles(app, testing_key).value, [LIBRARY[testing].options[0]])
        skipped = app.session_state.athletic_evidence["responses"][film]
        self.assertTrue(skipped["skipped"])
        self.assertFalse(skipped.get("choices"))
        app.button(key="stage2_reopen_0").click().run()
        self.assertFalse(tiles(app, film_key).value)
        tiles(app, "athletic_group_0").set_value([testing]).run()
        self.assertNotIn(film, app.session_state.athletic_evidence["responses"])
        self.assertEqual(tiles(app, testing_key).value, [LIBRARY[testing].options[0]])
        finish_athletics(app)
        records = app.session_state.experience_profile["athletic_records"]
        self.assertEqual([row["behavior"] for row in records], [testing])
        self.assertEqual(records[0]["structured_actions"][0]["answer_id"], LIBRARY[testing].answers[0].id)

    def test_global_budget_allows_multiple_questions_and_reserves_execution(self):
        plan = {}
        for category in CATEGORIES:
            choices = [label for label, branch in LIBRARY.items() if branch.category == category]
            picked = guided_branches(category, choices, plan, {})
            if picked:
                plan[category] = picked
            self.assertLessEqual(sum(map(len, plan.values())), FOLLOWUP_BUDGET)
        self.assertGreater(len(plan[CATEGORIES[0]]), 1)
        self.assertTrue(plan[CATEGORIES[-1]])
        self.assertEqual(sum(map(len, plan.values())), FOLLOWUP_BUDGET)

    def test_athletic_analogy_never_changes_career_readiness(self):
        import pandas as pd
        from athletic_connections import athletic_connections
        from career_matching import ASSET_DIR
        from career_readiness import STRETCH
        from discovery import _decision_engine

        careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        index = careers[careers["Title"] == "Data Scientists"].index[0]
        occupation = careers.loc[index]
        self.assertFalse(athletic_connections([], occupation))
        action = LIBRARY["Analyzing game film"].options[0]
        self.assertEqual(athletic_connections([{"content": action}], occupation)[0][0], action)
        result = _decision_engine().assess(
            index, {}, ["Analyzing data", "Learning new technologies"], ["Technology and games"], {},
        )
        self.assertEqual(result.category, STRETCH)
        self.assertFalse(result.transfers)

    def test_skip_followup_keeps_behavior_but_discards_answers(self):
        app = journey_app(default_timeout=20).run()
        click_button(app, "Continue")
        label = "Analyzing game film"
        choose_behavior(app, label, [LIBRARY[label].options[0]])
        click_button(app, "Skip follow-up")
        self.assertEqual(app.session_state.athletic_evidence["step"], 0)
        finish_athletics(app)
        record = app.session_state.experience_profile["athletic_records"][0]
        self.assertEqual(record["behavior"], label)
        self.assertFalse(record["selected_actions"])
        self.assertFalse(record["structured_actions"])
