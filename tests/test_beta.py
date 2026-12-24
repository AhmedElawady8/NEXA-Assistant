import unittest
import egyptian, marketing


class EgyptianCopy(unittest.TestCase):
    def test_coffee(self):
        q = "اكتب سطر واحد بس بالمصري لإعلان عن قهوة لطلبة الجامعة بدون أي خصومات أو أسعار"
        r = marketing.draft(q, "ar", [], lambda *a: self.fail("unneeded generation"))
        self.assertIn("المحاضرة", r["answer"])
        self.assertNotRegex(r["answer"], "خصومات|أسعار|مقرّبة|جنيه|[0-9]")

    def test_work_version(self):
        self.assertIn(
            "الشغل", egyptian.short_request("اكتب كابشن عن شنط للموظفين")["answer"]
        )

    def test_specific_constraints(self):
        for q in (
            "اكتب بوست عن قهوة لطلبة الجامعة بسعر ٢٠ جنيه",
            "اكتب إعلان رسمي عن كيك للشباب",
            "عايز هاشتاج عن الشاي",
            "اكتب إعلان بالانجليزي عن شنط للموظفين",
        ):
            self.assertIsNone(egyptian.short_request(q))

    def test_consistency(self):
        b = marketing.Brief(
            product="قهوة مختصة",
            brand="Base & Co",
            audience="طلبة الجامعة",
            goal="orders",
            channel="Instagram",
            detail="الطلب قبل الضهر",
        )
        a, c = [body for _, body in marketing.campaign(b, True)["cards"][1:3]]
        self.assertNotEqual(a, c)
        self.assertEqual(a.split("؟")[-1], c.split("؟")[-1])
        for value in [b.detail, b.product, b.brand, "اطلب دلوقتي"]:
            self.assertIn(value, a)

    def test_reject_claims(self):
        for text in [
            "جرّب شحن مجاني",
            "قهوة مقرّبة ودافئة للجامعة",
            "اكتب إعلان بالمصري",
            "النهارده خصم كبير",
        ]:
            self.assertFalse(marketing.review(text, "ar", "إعلان قهوة"))

    def test_workshop(self):
        x, y = egyptian.versions("ورشة تصوير", "طلاب", "اطلب دلوقتي")
        for item in (x, y):
            self.assertIn("احجز مكانك", item)
