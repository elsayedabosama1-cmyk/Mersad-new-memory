import json, os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import gateway as g
import ingest

NOW = int(time.time() * 1000)


def rec(i, title='خبر تجريبي', at=None, **kw):
    r = {'id': f'id{i}', 'title': title, 'outlet': 'جهة', 'published_at': at or NOW - 3600000, 'first_seen': NOW, 'schema': 1}
    r.update(kw)
    return r


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        g.ITEMS = os.path.join(self.d, 'items'); g.MEM = self.d

    def test_idempotent(self):
        a, d, r = g.write_items([rec(1), rec(2)])
        self.assertEqual((a, d, len(r)), (2, 0, 0))
        a, d, r = g.write_items([rec(1), rec(2), rec(3)])
        self.assertEqual((a, d), (1, 2))
        self.assertEqual(g.audit()[0], 3)

    def test_rejects(self):
        bad = [rec(1, title=''), {'id': 'x'}, rec(2, extra=1), rec(3, at=5), rec(4, title='خبر عن رادار مصر')]
        a, d, r = g.write_items(bad)
        self.assertEqual(a, 0); self.assertEqual(len(r), 5)

    def test_append_only(self):
        g.write_items([rec(1)])
        f = g.month_file(NOW - 3600000)
        before = open(f, encoding='utf-8').read()
        g.write_items([rec(2)])
        self.assertTrue(open(f, encoding='utf-8').read().startswith(before))

    def test_norm(self):
        self.assertEqual(g.norm_title('أَخبارُ، مصر!'), g.norm_title('اخبار مصر'))
        self.assertEqual(g.norm_title('مدرسة'), g.norm_title('مدرسه'))

    def test_gap_recovery(self):
        # توقف: المصدر مسح القديم، الذاكرة تحتفظ به
        g.write_items([rec(1), rec(2)])
        g.write_items([rec(2), rec(3)])
        self.assertEqual(g.known_ids(), {'id1', 'id2', 'id3'})

    def test_to_record_matches_gateway(self):
        it = {'id': 'a1', 't': 'عنوان', 'src': 'جهة', 'at': NOW - 1000, 'srcUrl': 'https://x.test/1', 'b': 'المصدر: جهة', 'img': 'u', 'auto': 1}
        r = ingest.to_record(it, NOW)
        self.assertIsNone(g.validate(r)); self.assertFalse(r['has_summary']); self.assertTrue(r['has_image'])

    def test_audit_detects_duplicate(self):
        g.write_items([rec(1)])
        f = g.month_file(NOW - 3600000)
        open(f, 'a', encoding='utf-8').write(open(f, encoding='utf-8').read())
        self.assertTrue(g.audit()[1])


if __name__ == '__main__':
    unittest.main()
