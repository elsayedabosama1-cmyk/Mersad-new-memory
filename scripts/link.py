#!/usr/bin/env python3
"""محرك الربط (2): يجمع الأخبار المتشابهة في قصة واحدة. قواعد وتشابه كلمات فقط، من غير نموذج لغوي.

المخرج مشتق ويُعاد بناؤه كل مرة من الذاكرة: memory/derived/stories.json
القصة = أخبار من جهات مختلفة خلال 48 ساعة بينها تشابه كلمات عالي. الجهة المستقلة تتحسب بالاسم.
لا يحكم بصحة أي خبر. العدد يعني كام جهة نشرت، مش إنها صادقة.
"""
import json, os, re, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gateway as g

WINDOW = 48 * 3600 * 1000
STOP = set('في من على الى الي عن مع هذا هذه ذلك التي الذي بعد قبل خلال ان انه انها كان كانت يكون ما لا لم لن قد او ثم بين حتي حتى كل بعض اول اخر امس اليوم غدا عاجل فيديو صور شاهد بالفيديو بالصور'.split())
MIN_SHARED = 3
MIN_JACCARD = 0.34


def tokens(norm):
    out = set()
    for w in norm.split():
        if w.startswith('ال') and len(w) > 4:
            w = w[2:]
        if len(w) >= 3 and w not in STOP and not w.isdigit():
            out.add(w)
    # الأرقام المهمة (غير سنة مفردة) تفيد التطابق
    for w in norm.split():
        if w.isdigit() and len(w) >= 2:
            out.add('#' + w)
    return out


def prepare(r):
    """يحسب الحقول المشتقة اللي التجميع بيعتمد عليها: التطبيع والكلمات وعلامات التاريخ.

    أي عنصر بيوصل لـ similar() لازم يعدي من هنا، سواء جه من الملفات أو من اختبار،
    عشان مفيش عنصر يوصل من غير '_dm' (ده اللي كان بيوقف الاختبارات والتشغيل).
    """
    r['_norm'] = g.norm_title(r['title'])
    r['_tok'] = tokens(r['_norm'])
    r['_dm'] = date_marks(r['_norm'])
    return r


def load_items():
    items = []
    d = g.ITEMS
    for f in sorted(os.listdir(d)):
        if f.endswith('.jsonl'):
            for line in open(os.path.join(d, f), encoding='utf-8'):
                if line.strip():
                    items.append(prepare(json.loads(line)))
    items.sort(key=lambda x: x['published_at'])
    return items


_MONTHS = 'يناير فبراير مارس ابريل مايو يونيو يوليو اغسطس سبتمبر اكتوبر نوفمبر ديسمبر'.split()
_DAYS = 'السبت الاحد الاثنين الثلاثاء الاربعاء الخميس الجمعه'.split()
_DATE = re.compile(r'(\d{1,2})\s+(' + '|'.join(_MONTHS) + ')')


def date_marks(norm):
    marks = set(m.group(1) + m.group(2) for m in _DATE.finditer(norm))
    marks |= {w for w in norm.split() if w in _DAYS}
    return marks


def similar(a, b):
    ma, mb = a['_dm'], b['_dm']
    if ma and mb and ma.isdisjoint(mb):
        return False  # عنوانين بتاريخ أو يوم مختلف: غالبا خبر يومي متكرر مش نفس الحدث
    if abs(a['published_at'] - b['published_at']) > WINDOW:
        return False
    inter = a['_tok'] & b['_tok']
    if len(inter) < MIN_SHARED:
        return False
    return len(inter) / len(a['_tok'] | b['_tok']) >= MIN_JACCARD


def cluster(items):
    """تجميع مرتبط بالمرساة: الخبر ينضم لقصة لو شبه عنوان أول خبر فيها (المرساة)، فمفيش تسلسل بيربط قصص مختلفة."""
    clusters = []   # كل عنصر: [anchor_index, [indexes]]
    inv = {}        # كلمة -> قصص مرساتها فيها
    for i, it in enumerate(items):
        best, best_score = None, 0.0
        cands = set()
        for t in it['_tok']:
            cands.update(inv.get(t, ()))
        for c in cands:
            a = items[clusters[c][0]]
            if not similar(a, it):
                continue
            score = len(a['_tok'] & it['_tok']) / len(a['_tok'] | it['_tok'])
            if score > best_score:
                best, best_score = c, score
        if best is None:
            clusters.append([i, [i]])
            for t in it['_tok']:
                inv.setdefault(t, []).append(len(clusters) - 1)
        else:
            clusters[best][1].append(i)
    return [c[1] for c in clusters]


def build():
    items = load_items()
    stories = []
    for idxs in cluster(items):
        mem = [items[i] for i in idxs]
        outlets = sorted({m['outlet'] for m in mem if m['outlet'] != 'غير معروف'})
        if len(mem) < 2 or len(outlets) < 2:
            continue
        mem.sort(key=lambda m: m['published_at'])
        sid = 's' + hashlib.md5(mem[0]['id'].encode()).hexdigest()[:10]
        stories.append({'id': sid, 'title': mem[0]['title'], 'first_at': mem[0]['published_at'], 'last_at': mem[-1]['published_at'],
                        'outlets': outlets, 'independent_outlets': len(outlets), 'items': [{'id': m['id'], 'outlet': m['outlet'], 'url': m.get('url', ''), 'at': m['published_at']} for m in mem]})
    stories.sort(key=lambda s: (-s['independent_outlets'], -s['last_at']))
    return items, stories


def main():
    items, stories = build()
    os.makedirs(os.path.join(g.MEM, 'derived'), exist_ok=True)
    g.write_json(os.path.join(g.MEM, 'derived', 'stories.json'), {'schema': 1, 'note': 'مشتق ويُعاد بناؤه. عدد الجهات يعني كام جهة نشرت، لا يعني صحة الخبر.', 'items_considered': len(items), 'stories': stories[:500]})
    print(json.dumps({'items': len(items), 'stories': len(stories), 'top': [(s['independent_outlets'], s['title'][:60]) for s in stories[:5]]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
