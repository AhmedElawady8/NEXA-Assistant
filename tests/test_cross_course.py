import unittest
from answers import focus, resolve, eligible, question_keys
from language import dialect


class CourseContext(unittest.TestCase):
    def test_language_switch(self):
        previous = dict(selected=True, focus=focus("How much is the Cedar course?"))
        query, used, missing = resolve(dialect("وامتى بتبدأ؟", True), previous)
        self.assertTrue(used and not missing)
        self.assertTrue(eligible(query, question_keys(query), "Cedar starts on 12 May."))
        self.assertFalse(eligible(query, question_keys(query), "Maple starts on 20 June."))
        self.assertFalse(eligible(query, question_keys(query), "Cedar costs 475 EGP."))

    def test_only_generic(self):
        self.assertEqual(focus("How much is the course?")["subject"], "course")
