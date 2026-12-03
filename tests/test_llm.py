import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import llm_assist


class T(unittest.TestCase):
    def test_input_only_titles_and_outlets(self):
        import gateway as g
        root = os.path.join(os.path.dirname(__file__), '..', 'memory')
        old = (g.MEM, g.ITEMS)
        g.MEM, g.ITEMS = root, os.path.join(root, 'items')
        try:
            rows = llm_assist.build_input()
        finally:
            g.MEM, g.ITEMS = old
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(set(r), {'id', 'outlets', 'headlines'})
            for h in r['headlines']:
                self.assertEqual(set(h), {'t', 'o'})

    def test_no_key_skips(self):
        os.environ.pop('GEMINI_API_KEY', None)
        llm_assist.main()


if __name__ == '__main__':
    unittest.main()
