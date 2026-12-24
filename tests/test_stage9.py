"""Regression checks for scoped campaign revisions, including isolation and resets."""

import unittest
from unittest.mock import Mock
import creative9 as c
import local_ai
from copy_editor import english_item

Q = "اكتب كابشن بالمصري عن شنطة سفر من North Coast. اذكر السعر ٢٥٠ جنيه."


class Revisions(unittest.TestCase):
    def setUp(self):
        self.state, _ = c.get_state(Q, "en", {})
        self.previous = dict(
            copy_memory=self.state,
            id=45,
            status="draft",
            answer="بتسافر كل أسبوع؟ شوف شنطة سفر من North Coast بـ٢٥٠ جنيه.",
        )

    def test_original(self):
        self.assertEqual(
            (
                self.state["lang"],
                self.state["brand"],
                self.state["product"],
                self.state["price"],
            ),
            ("ar", "North Coast", "شنطة سفر", "٢٥٠ جنيه"),
        )

    def test_direct(self):
        gen = Mock(return_value=self.previous["answer"])
        r = c.write(Q, "ar", {}, gen)
        self.assertEqual(r["answer"], self.previous["answer"])
        self.assertNotIn("copy_source", r)
        self.assertEqual(gen.call_count, 1)

    def test_no_history_leak(self):
        q = "اكتب بوست بالمصري عن شال من Nada."
        gen = Mock(return_value="نفسك في شال من Nada؟ ابعتلنا.")
        r = c.write(q, "ar", self.previous, gen)
        self.assertNotIn("context", r)
        self.assertFalse(gen.call_args.args[1])
        self.assertNotIn("North Coast", str(r))

    def test_english_product(self):
        self.assertEqual(
            english_item(
                "Write a short caption for WestBay bags for your daily commute."
            ),
            "WestBay bags",
        )

    def test_price_removed(self):
        gen = Mock(
            return_value="بتسافر كتير؟ ابعتلنا رسالة عن شنطة سفر من North Coast."
        )
        r = c.write("شيل السعر وخليهم يبعتوا رسالة", "ar", self.previous, gen)
        self.assertEqual(r["context"], 45)
        self.assertTrue(r["copy_memory"]["message"])
        self.assertNotIn("٢٥٠", str(gen.call_args))
        self.assertNotIn("٢٥٠", str(r))
        self.assertEqual(self.state["price"], "٢٥٠ جنيه")

    def test_price_change(self):
        s, f = c.get_state("خلي السعر ٣٢٠ جنيه", "ar", self.state)
        self.assertTrue(f)
        self.assertNotIn("٢٥٠", s["original"])
        self.assertFalse(c.valid(self.previous["answer"], s, ""))

    def test_language_switch(self):
        s, f = c.get_state("Now in English. No price.", "ar", self.state)
        self.assertTrue(f)
        self.assertEqual(s["lang"], "en")
        self.assertFalse(c.valid("North Coast bags for 250 EGP.", s, ""))
        self.assertTrue(c.valid("Heading out? Pack your North Coast bag.", s, ""))
        s, _ = c.get_state("ارجع للمصري", "en", s)
        self.assertEqual(s["lang"], "ar")

    def test_reset(self):
        self.assertEqual(c.get_state("موضوع جديد", "ar", self.state), (None, False))
        s, f = c.get_state(
            "New campaign. Write a headline for Pico pencils.", "ar", self.state
        )
        self.assertFalse(f)
        self.assertNotIn("North Coast", str(s))

    def test_rename(self):
        s, f = c.get_state("خلي الاسم الجديد «سكة تانية» بدل القديم.", "ar", self.state)
        self.assertTrue(f)
        self.assertEqual(s["brand"], "سكة تانية")
        self.assertNotIn("North Coast", s["original"])
        self.assertFalse(c.valid(self.previous["answer"], s, ""))

    def test_context_survives_multiple_edits(self):
        s = self.state
        for q in [
            "اختصره",
            "بلاش السعر",
            "خليه أبسط",
            "غير البداية",
            "خليه للطلبة",
            "رجع الاسم زي ما هو",
        ]:
            s, f = c.get_state(q, "ar", s)
            self.assertTrue(f)
        self.assertEqual(s["brand"], "North Coast")
        self.assertEqual(s["price"], "")
        self.assertEqual(s["turn"], 7)

    def test_invented_claim(self):
        for claim in ["خصم ١٠٪", "شحن مجاني", "ضمان", "ببلاش", "ضمان سنة"]:
            self.assertFalse(
                c.valid(self.previous["answer"] + " " + claim, self.state, Q)
            )

    def test_limit(self):
        self.assertFalse(
            c.valid(self.previous["answer"], self.state, "اختصره في ٣ كلمات")
        )

    def test_absent_model(self):
        self.assertFalse(local_ai.ready())

    def test_opt_out(self):
        for q in [
            Q,
            "اكتب إعلان عن قهوة لطلبة الجامعة",
            "Write a caption for RunWell socks.",
        ]:
            r = c.write(q, "ar", {}, Mock(return_value=""), allow_templates=False)
            self.assertEqual(r["status"], "clarify")
            self.assertNotIn("copy_source", r)

    def test_no_legacy_fallback(self):
        import marketing

        for q, lang in [(Q, "ar"), ("Write a caption for RunWell socks.", "en")]:
            r = marketing.draft(
                q, lang, [], Mock(return_value=""), allow_templates=False
            )
            self.assertEqual(r["status"], "clarify")

    def test_opt_out_allows_valid_copy(self):
        r = c.write(
            Q,
            "ar",
            {},
            Mock(return_value=self.previous["answer"]),
            allow_templates=False,
        )
        self.assertEqual(r["status"], "draft")
        self.assertNotIn("copy_source", r)

    def test_shorter_must_be_shorter(self):
        same = self.previous["answer"] + " إيه رأيك؟"
        shorter = "شوف شنطة سفر من North Coast بـ٢٥٠ جنيه."
        r = c.write("اختصره", "ar", self.previous, Mock(side_effect=[same, shorter]))
        self.assertEqual(r["answer"], shorter)
        self.assertEqual(r["attempts"], 2)

    def test_explicit_reset_is_not_revision(self):
        q = "موضوع جديد. اكتب بوست بالمصري عن شال من نجمة."
        r = c.write(
            q, "ar", self.previous, Mock(return_value="نفسك في شال من نجمة؟ ابعتلنا.")
        )
        self.assertNotIn("context", r)
        self.assertNotIn("North Coast", str(r))

    def test_empty_answer_retries(self):
        draft = Mock(side_effect=["", self.previous["answer"]])
        out = c.write(Q, "ar", {}, draft)
        self.assertEqual(out["attempts"], 2)
        self.assertEqual(out["answer"], self.previous["answer"])

    def test_instructions_are_not_copy(self):
        self.assertFalse(
            c.valid(self.previous["answer"] + " خليهم يبعتوا رسالة", self.state, Q)
        )

    def test_no_reinstatement(self):
        memory, _ = c.get_state("شيل السعر", "ar", self.state)
        self.assertFalse(c.valid(self.previous["answer"], memory, "غير بداية الإعلان"))

    def test_wrong_language(self):
        self.assertFalse(c.valid("North Coast backpacks in ٢٥٠ جنيه.", self.state, Q))

    def test_diacritics(self):
        s, _ = c.get_state("اكتب إعلان بالمصري عن كتاب من حِكاية.", "ar", {})
        self.assertEqual(s["brand"], "حِكاية")

    def test_translation_and_rename(self):
        last = self.previous
        for q, name, term in [
            ("شيل السعر وخلي الناس تبعت رسالة", "North Coast", "شنطة سفر"),
            (
                "Now in English. Use travel bag for the product. No price.",
                "North Coast",
                "travel bag",
            ),
            ("ارجع للمصري وخلي الاسم الجديد «طريق» بدل القديم.", "طريق", "شنطة سفر"),
        ]:
            r = c.write(q, "ar", last, Mock(return_value=""))
            self.assertEqual(r["status"], "draft", q)
            self.assertIn(term, r["answer"])
            self.assertIn(name, r["answer"])
            self.assertNotIn("٢٥٠", r["answer"])
            last = r

    def test_no_false_price(self):
        q = "خلي السعر ٧٨٠ جنيه"
        r = c.write(
            q,
            "ar",
            self.previous,
            Mock(side_effect=AssertionError("unnecessary inference")),
        )
        self.assertEqual(r["answer"], self.previous["answer"].replace("٢٥٠", "٧٨٠"))
        self.assertEqual(r["attempts"], 0)

    def test_wrong_dialect(self):
        self.assertFalse(c.valid("ديالك " + self.previous["answer"], self.state, Q))

    def test_offer_leak(self):
        self.assertFalse(c.valid("مجانا " + self.previous["answer"], self.state, Q))

    def test_cta_direction(self):
        s, _ = c.get_state("خليه يبعت رسالة", "ar", self.state)
        self.assertFalse(c.valid(self.previous["answer"] + " العميل بعت رسالة.", s, Q))

    def test_new_audience(self):
        a, _ = c.get_state("خليه للمدرسين", "ar", self.state)
        b, _ = c.get_state("اختصره", "ar", a)
        self.assertIn("للمدرسين", c.constraints(b))

    def test_explicit_added_price(self):
        first, _ = c.get_state("اكتب كابشن بالمصري عن مخدة من Luna", "ar", {})
        second, _ = c.get_state("خلي السعر ٩٠ جنيه", "ar", first)
        r = c.write(
            "خليهم يبعتوا رسالة",
            "ar",
            dict(copy_memory=second, status="draft", answer="مخدة من Luna بـ٩٠ جنيه."),
            Mock(return_value="شوف مخدة من Luna بـ٩٠ جنيه. ابعتلنا رسالة."),
        )
        self.assertEqual(r["status"], "draft")

    def test_no_autofill_from_bad_answer(self):
        prev = dict(self.previous, answer="ابعتلنا بياناتك", status="clarify")
        r = c.write("شيل السعر", "ar", prev, Mock(return_value=""))
        self.assertEqual(r["status"], "clarify")
