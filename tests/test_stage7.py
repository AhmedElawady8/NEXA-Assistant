from unittest import TestCase
from unittest.mock import Mock
import copy_editor as editor
from marketing import draft, review


class CopyChecks(TestCase):
    def test_message_direction(self):
        q = "اكتب سطر بالمصري عن عصير من ندى"
        self.assertFalse(editor.validate(q, "ابعتلنا عصير من ندى", "ندى"))
        self.assertTrue(editor.validate(q, "جرّب عصير من ندى وابعتلنا رأيك", "ندى"))

    def test_keep_brand(self):
        q = "اكتب كابشن بالمصري عن حقيبة من براند اسمه Vento"
        gen = Mock(side_effect=["شوف حقيبة VENTO", "بتدوّر على حقيبة؟ اختار Vento."])
        r = draft(q, "ar", [], gen)
        self.assertEqual(r["attempts"], 2)
        self.assertIn("Vento", r["answer"])
        self.assertNotIn("copy_source", r)

    def test_negative_is_not_permission(self):
        self.assertFalse(review("جرّب خصم جديد", "ar", "اكتب إعلان من غير خصم"))
        self.assertFalse(review("Free shipping", "en", "No free shipping"))
        self.assertFalse(review("سعره ٤٥ جنيه", "ar", "سعره ٤ جنيه"))

    def test_alternative(self):
        q = "اكتب إعلان بالمصري عن صابون من Dalia"
        r = draft(q, "ar", [], Mock(return_value="اشتر الآن وحقق مبيعات مضمونة"))
        self.assertEqual(r.get("copy_source"), "editorial")
        self.assertIn("صابون", r["answer"])
        self.assertIn("Dalia", r["answer"])

    def test_no_unsupported_brand(self):
        q = "اكتب بوست عن منتج جديد"
        r = draft(q, "ar", [], Mock(return_value="احصل على خصم ٥٠٪"))
        self.assertEqual(r["status"], "clarify")

    def test_workshop(self):
        q = "اكتب كابشن لورشة نحت اسمها حجر في الدقي."
        self.assertIn("ورشة نحت", editor.grounded(q, "حجر"))

    def test_price(self):
        q = "اكتب إعلان بالمصري عن كشكول من Nada. اذكر السعر ٨٠ جنيه من غير عروض."
        self.assertIn("٨٠ جنيه", editor.grounded(q, "Nada"))

    def test_formal(self):
        self.assertEqual(editor.polish("اختر الآن"), "اختار دلوقتي")
        self.assertEqual(editor.polish("معناه"), "معناه")

    def test_english_is_unchanged(self):
        gen = Mock(return_value="A quiet moment with tea.")
        r = draft("Write a line for tea", "en", [], gen)
        self.assertEqual(r["answer"], gen.return_value)

    def test_cross_product(self):
        self.assertFalse(
            editor.validate(
                "اكتب إعلان لورشة رسم اسمها لون",
                "ورشة رسم لون. ابعتلنا نختار بوكيه ورد.",
                "لون",
            )
        )
        self.assertFalse(
            editor.validate("بوست عن عصير من سما", "جرب عصير سما مع الشاي", "سما")
        )
