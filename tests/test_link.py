import os, sys, unittest, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import gateway as g, link

NOW = int(time.time() * 1000)


def it(i, title, outlet, at=NOW):
    # بنجهّز العنصر بنفس دالة الإنتاج، مش بإيدينا، عشان الاختبار يختبر الكود الحقيقي
    return link.prepare({'id': f'i{i}', 'title': title, 'outlet': outlet, 'published_at': at,
                         'first_seen': NOW, 'schema': 1})


class L(unittest.TestCase):
    def groups(self, items):
        items.sort(key=lambda x: x['published_at'])
        return [sorted(items[i]['id'] for i in c) for c in link.cluster(items)]

    def test_same_event_two_outlets(self):
        a = it(1, 'السيطرة على حريق في مصنع ملابس بثان المحلة مساء الأربعاء', 'أ')
        b = it(2, 'السيطرة على حريق بمصنع ملابس في ثاني المحلة مساء الأربعاء من غير إصابات', 'ب', NOW + 60000)
        self.assertIn(['i1', 'i2'], self.groups([a, b]))

    def test_different_events_not_linked(self):
        a = it(1, 'ارتفاع سعر الذهب اليوم عيار 21 في مصر', 'أ')
        b = it(2, 'انطلاق امتحانات الفصل الدراسي الأول بمحافظة الغربية', 'ب', NOW + 60000)
        self.assertEqual(len(self.groups([a, b])), 2)

    def test_window_respected(self):
        a = it(1, 'السيطرة على حريق في مصنع ملابس بثان المحلة', 'أ')
        b = it(2, 'السيطرة على حريق في مصنع ملابس بثان المحلة', 'ب', NOW + 3 * 86400000)
        self.assertEqual(len(self.groups([a, b])), 2)

    def test_no_chaining(self):
        a = it(1, 'حريق مصنع ملابس المحلة الكبرى اليوم', 'أ')
        b = it(2, 'حريق مصنع ملابس المحلة الكبرى ثاني محافظ الغربية يتفقد', 'ب', NOW + 1000)
        c = it(3, 'محافظ الغربية يتفقد مستشفى طنطا الجامعي ويعلن تطوير', 'ج', NOW + 2000)
        gs = self.groups([a, b, c])
        self.assertFalse(any({'i1', 'i3'} <= set(x) for x in gs))

    def test_recurring_daily_price_not_linked(self):
        a = it(1, 'سعر الدولار اليوم الثلاثاء 10 نوفمبر 2026 في البنوك', 'أ')
        b = it(2, 'سعر الدولار اليوم الخميس 12 نوفمبر 2026 في البنوك', 'ب', NOW + 1000)
        self.assertEqual(len(self.groups([a, b])), 2)


if __name__ == '__main__':
    unittest.main()
