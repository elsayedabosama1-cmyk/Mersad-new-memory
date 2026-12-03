#!/usr/bin/env python3
"""مساعد LLM مجاني، وضع الظل فقط. يشوف عناوين عامة فقط (عنوان + جهة)، ومفيش نشر.

يقترح: (1) قصص منفصلة ممكن تكون نفس الحدث، (2) ملخص محايد من سطر لكل قصة متعددة المصادر.
المخرج: memory/derived/llm_shadow.json للمراجعة البشرية. المفتاح من متغير بيئة GEMINI_API_KEY (مش في أي ملف).
بيتشغل مرات قليلة في اليوم بسبب حدود الطبقة المجانية: دفعة واحدة لكل استدعاء.
"""
import json, os, sys, time, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gateway as g

MODEL = os.environ.get('LLM_MODEL', 'gemini-flash-lite-latest')
MAX_STORIES = 40
PROMPT = ('انت مساعد لغرفة أخبار مصرية. هتاخد قايمة قصص، كل قصة ليها رقم وعنوان واحد او اكتر من جهات مختلفة. '
          'مهمتك: (1) merge: اقترح ارقام قصص تبدو نفس الحدث بالظبط ومنفصلة بالغلط. اذكر فقط لو متأكد، مع سبب قصير. '
          '(2) summaries: لكل قصة فيها اكتر من جهة، جملة واحدة محايدة بالمصري المبسط من العناوين فقط، بدون اي معلومة مش موجودة في العناوين. '
          'ممنوع تقول ان خبر صحيح او كاذب. رد JSON فقط بالشكل {"merge":[{"ids":["..",".."],"why":".."}],"summaries":{"id":"جملة"}}')


def build_input():
    d = json.load(open(os.path.join(g.MEM, 'derived', 'stories.json'), encoding='utf-8'))['stories']
    titles = {}
    for f in sorted(os.listdir(g.ITEMS)):
        if f.endswith('.jsonl'):
            for line in open(os.path.join(g.ITEMS, f), encoding='utf-8'):
                if line.strip():
                    r = json.loads(line); titles[r['id']] = (r['title'], r['outlet'])
    d.sort(key=lambda s: -s['first_at'])
    rows = []
    for s in d[:MAX_STORIES]:
        hs = [titles[i['id']] for i in s['items'][:4] if i['id'] in titles]
        if hs:
            rows.append({'id': s['id'], 'outlets': s['independent_outlets'], 'headlines': [{'t': t, 'o': o} for t, o in hs]})
    return rows


def call(rows, key):
    body = {'contents': [{'parts': [{'text': PROMPT + '\n' + json.dumps(rows, ensure_ascii=False)}]}],
            'generationConfig': {'temperature': 0.1, 'responseMimeType': 'application/json'}}
    req = urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent' % MODEL,
                                 data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = json.load(r)
    return json.loads(out['candidates'][0]['content']['parts'][0]['text'])


def main():
    key = os.environ.get('GEMINI_API_KEY', '')
    if not key:
        print('no key; skipping'); return
    rows = build_input()
    try:
        res = call(rows, key)
    except urllib.error.HTTPError as e:
        print('llm http', e.code); return
    ids = {r['id'] for r in rows}
    merges = [m for m in res.get('merge', []) if isinstance(m, dict) and len(m.get('ids', [])) >= 2 and all(i in ids for i in m['ids'])]
    sums = {k: v for k, v in res.get('summaries', {}).items() if k in ids and isinstance(v, str)}
    blob = json.dumps([merges, sums], ensure_ascii=False)
    if g.DENY.search(blob):
        merges, sums = [], {}  # القاعدة: أي ذكر لاسم ممنوع يلغي المخرج بالكامل
    g.write_json(os.path.join(g.MEM, 'derived', 'llm_shadow.json'),
                 {'schema': 1, 'mode': 'shadow', 'model': MODEL, 'at': int(time.time() * 1000), 'merge_suggestions': merges, 'summaries': sums,
                  'note': 'اقتراحات للمراجعة البشرية فقط. مفيش نشر.'})
    print(json.dumps({'merges': len(merges), 'summaries': len(sums)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
