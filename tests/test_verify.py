import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import verify


class V(unittest.TestCase):
    def test_claims_arabic_digits(self):
        self.assertIn(('قتيل', 12.0), verify.claims('مقتل ١٢ قتيل في الحادث'))

    def test_plural_unit_grouped(self):
        self.assertEqual(verify.claims('سقوط 5 قتلى'), [('قتيل', 5.0)])

    def test_denial(self):
        self.assertTrue(verify.has_denial('الحكومة تنفي شائعات رفع الأسعار'))
        self.assertFalse(verify.has_denial('الحكومة تعلن خطة جديدة'))

    def test_conflict_detected_not_judged(self):
        story = {'id': 's1', 'title': 't', 'independent_outlets': 2, 'items': [
            {'id': 'a', 'outlet': 'أ', 'url': 'u1'}, {'id': 'b', 'outlet': 'ب', 'url': 'u2'}]}
        r = verify.verify_story(story, {'a': 'مقتل 5 شهيد في القصف', 'b': 'ارتفاع الحصيلة إلى 9 شهيد'})
        self.assertEqual(len(r['number_conflicts']), 1)
        self.assertNotIn('صحيح', r['label']); self.assertNotIn('كاذب', r['label'])

    def test_same_number_no_conflict(self):
        story = {'id': 's1', 'title': 't', 'independent_outlets': 2, 'items': [
            {'id': 'a', 'outlet': 'أ', 'url': ''}, {'id': 'b', 'outlet': 'ب', 'url': ''}]}
        r = verify.verify_story(story, {'a': 'إصابة 4 شخص', 'b': 'إصابة 4 شخص بالقصف'})
        self.assertEqual(r['number_conflicts'], [])


if __name__ == '__main__':
    unittest.main()
