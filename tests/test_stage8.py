import unittest
from unittest.mock import Mock

import answers
import copy_editor as edit
import language
import marketing
from data import read


class FieldTests(unittest.TestCase):
    def test_no_invented_performance(self):
        q = "Write a headline for Terra bottles."
        r = marketing.draft(
            q, "en", [], Mock(return_value="Terra bottles keep drinks cold.")
        )
        self.assertNotIn("cold", r["answer"])

    def test_monthly(self):
        doc = read(
            "price.txt", b"Delta costs 80 EGP per month.\nDelta costs 900 EGP per year."
        )
        r = answers.answer(doc, "Delta monthly price?", False, {})
        self.assertIn("80 EGP", r["answer"])

    def test_seats(self):
        doc = read("plans.txt", "Lune includes 7 seats.\nنور تشمل ٣ مقاعد.".encode())
        self.assertIn("7", answers.answer(doc, "عدد المقاعد Lune", True, {})["answer"])

    def test_no_quantity_confusion(self):
        self.assertEqual(language.dialect("How much did we sell?"), "sales")
        self.assertNotEqual(language.dialect("How many items did we sell?"), "sales")

    def test_following_a_switch(self):
        doc = read(
            "times.txt",
            b"Daybreak costs 70 EGP.\nDaybreak starts in July.\nNight starts in June.",
        )
        first = answers.answer(doc, "How much does Daybreak cost?", False, {})
        second = answers.answer(
            doc, language.dialect("وامتى بتبدأ؟", True), True, dict(first, id=1)
        )
        self.assertIn("July", second["answer"])
        self.assertEqual(second["context"], 1)

    def test_multiword(self):
        self.assertEqual(edit.brief("بوست عن شال من Red Apple للشتا"), "Red Apple")
        self.assertEqual(edit.brief("بوست عن شال من «ليل ونهار»"), "ليل ونهار")

    def test_no_occasion_loss(self):
        q = "اكتب إعلان بالمصري عن تنظيف البيت من صفا قبل العيد"
        self.assertFalse(edit.validate(q, "جرّب تنظيف البيت من صفا", "صفا"))
        self.assertIn("قبل العيد", edit.grounded(q, "صفا"))

    def test_bad_output(self):
        q = "اكتب إعلان عن حافظة جلد من Lima"
        for s in [
            "**كابشن** جرّب حافظة جلد من Lima",
            "جرّب حافظة من Lima",
            "جرّب حافظة جلد من Lima بضمان",
            "جرّب حافظة جلد من Lima بأسعار مخفضة",
        ]:
            self.assertFalse(edit.validate(q, s, "Lima"), s)

    def test_edited_label(self):
        q = "اكتب كابشن عن معطر جو من Scent"
        r = marketing.draft(
            q, "ar", [], Mock(return_value="هل تحتاج معطر جو من Scent؟")
        )
        self.assertEqual(r["copy_source"], "edited")
        self.assertIn("محتاج", r["answer"])

    def test_english_brand(self):
        q = "Write a headline for OakTrail rucksacks. No offers."
        model = Mock(side_effect=["Travel light.", "Explore with OakTrail rucksacks."])
        self.assertEqual(marketing.draft(q, "en", [], model)["attempts"], 2)

    def test_english_claim(self):
        q = "Write a headline for Atlas backpacks."
        r = marketing.draft(
            q, "en", [], Mock(return_value="Waterproof Atlas backpacks.")
        )
        self.assertEqual(r["copy_source"], "editorial")
        self.assertNotIn("Waterproof", r["answer"])

    def test_short_input(self):
        self.assertFalse(edit.validate("اكتب إعلان عن فنجان من ليل", "", "ليل"))
