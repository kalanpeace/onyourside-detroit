"""Offline validation and schema checks. No model or search calls."""

from unittest import TestCase

from pydantic import ValidationError

from agent.intake import Intake, Intent, _concern, _follow_up, _street, next_question


class IntakeTests(TestCase):
    def test_only_supported_paths(self):
        for key in ("auto", "hope", "pre", "pays", "lost", "help", "mail", "unrelated"):
            self.assertEqual(Intent(goal=key).goal, key)
        with self.assertRaises(ValidationError):
            Intent(goal="submit")
        with self.assertRaises(ValidationError):
            Intent(goal="pre", savings=5000)

    def test_short_text_required(self):
        for invalid in ("", " \n\t", None, "a" * 1501, "bill\0"):
            with self.assertRaises(ValueError):
                _concern(invalid)

    def test_sensitive_numbers_removed_without_altering_form_id(self):
        clean = _concern("  ¿Formulario 2368?\n 000-00-0000   demo@example.org")
        self.assertEqual(clean, "¿Formulario 2368? [private number] [email]")

    def test_only_verbatim_street(self):
        text = "I live at 2 Woodward Ave, Detroit, MI 48226. I owe $640."
        self.assertEqual(_street(text, "2 woodward ave"), "2 Woodward Ave")
        self.assertIsNone(_street(text, "2 Woodward Street"))
        self.assertIsNone(_street(text, "2 Woodward Ave, Detroit"))
        self.assertIsNone(_street("2 Woodward Ave, Boston, MA", "2 Woodward Ave"))
        self.assertIsNone(_street("$640 Main", "640 Main"))
        self.assertIsNone(_street("45 people", "45 people"))

    def test_follow_up_asks_only_one_missing_fact(self):
        self.assertIn("own", _follow_up("auto", "2 Woodward", None, None, None))
        self.assertIn("people", _follow_up("auto", "2 Woodward", True, None, None))
        self.assertIn("income", _follow_up("auto", "2 Woodward", True, 3, None))
        self.assertIsNone(_follow_up("auto", "2 Woodward", False, None, None))
        self.assertIsNone(_follow_up("auto", "2 Woodward", True, 3, 0))

    def test_optional_fields_have_strict_types(self):
        with self.assertRaises(ValidationError):
            Intake.model_validate(
                {
                    "goal": "hope",
                    "street": None,
                    "owner": "yes",
                    "people": 2,
                    "income": None,
                },
                strict=True,
            )

    def test_questions_skip_known_answers(self):
        self.assertEqual(next_question("auto", None, 2, 24000), "owner")
        self.assertEqual(next_question("hope", True, None, 24000), "people")
        self.assertEqual(next_question("hope", True, 2, None), "income")
        self.assertEqual(next_question("auto", True, 2, 0), "review")

    def test_no_financial_questions_for_other_routes(self):
        for goal in ("pre", "pays", "review"):
            self.assertEqual(next_question(goal, None, None, None), "owner")
            self.assertEqual(next_question(goal, True, None, None), "review")
            self.assertIsNone(_follow_up(goal, "2 Woodward", True, None, None))
        self.assertEqual(next_question("hope", False, None, None), "review")
