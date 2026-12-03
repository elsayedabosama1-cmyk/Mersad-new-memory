#!/usr/bin/env python3
"""محرك التحقق (3): يعدّ الجهات المستقلة ويلتقط الأرقام والنفي من العناوين ويعرض الاختلاف.

لا يقول صحيح أو كاذب أبدا. المخرج وصفي: كام جهة، هل في اختلاف في رقم، هل في نفي مذكور.
يشتغل على العناوين فقط، فبيفوته اللي جوه المتن. المخرج: memory/derived/verification.json
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gateway as g

_AR = str.maketrans('٠١٢٣٤٥٦٧٨٩٬٫', '0123456789,.')
_N = g.norm_title
UNITS = ['قتيل', 'قتلى', 'شهيد', 'شهداء', 'مصاب', 'مصابين', 'جريح', 'جرحى', 'وفاة', 'ضحية', 'ضحايا', 'مليار', 'مليون', 'الف', 'دولار', 'جنيه', 'يورو', 'ريال', 'درهم', 'طن', 'كيلومتر', 'حافله', 'منزل', 'شخص', 'اشخاص', 'متبرع', 'مدرسه', 'طالب']
UNITS = [_N(u) for u in UNITS]
_UNIT_RE = '|'.join(sorted(UNITS, key=len, reverse=True))
NUM = re.compile(r'(?<![\d.])(\d+(?:[.,]\d+)?)\s*(' + _UNIT_RE + r')')
DENIAL = re.compile(r'(?<!\w)(?:[وف]?)(?:ينفي|تنفي|نفي|نفت|تكذب|يكذب|تكذيب|شائعه|شائعات|غير صحيح|لا صحه|ينفون|تنفيان)(?!\w)')
# توحيد شكل الوحدة (جمع/مفرد) لمقارنة نفس الشيء
GROUP = {'قتلى': 'قتيل', 'شهداء': 'شهيد', 'مصابين': 'مصاب', 'جرحى': 'جريح', 'ضحايا': 'ضحية', 'اشخاص': 'شخص'}
GROUP = {_N(k): _N(v) for k, v in GROUP.items()}
STRONG = {'قتيل', 'شهيد', 'مصاب', 'جريح', 'وفاة', 'ضحية'}
STRONG = {_N(u) for u in STRONG}  # أرقام الضحايا نعرض اختلافها فقط لما تكون نفس الوحدة


def claims(title):
    t = title.translate(_AR)
    t = g.norm_title(t)
    out = []
    for m in NUM.finditer(t):
        v = float(m.group(1).replace(',', '')) if m.group(1).count('.') <= 1 else None
        u = GROUP.get(m.group(2), m.group(2))
        if v is not None:
            out.append((u, v))
    return out


def has_denial(title):
    t = g.norm_title(title)
    return bool(DENIAL.search(t)) or bool(re.search(r'(?<!\w)[وف]?نفى(?!\w)', t))


def verify_story(story, titles):
    """titles: {item_id: title}"""
    by_unit = {}
    denial_items = []
    for it in story['items']:
        t = titles.get(it['id'], '')
        if has_denial(t):
            denial_items.append(it['url'] or it['id'])
        for u, v in claims(t):
            by_unit.setdefault(u, {}).setdefault(v, set()).add(it['outlet'])
    conflicts = []
    for u, vals in by_unit.items():
        if len(vals) > 1 and u in STRONG:  # الأسعار والأرقام الاقتصادية بتختلف طبيعيا (عيارات، توقيتات) فمش بنعتبرها تعارض
            conflicts.append({'unit': u, 'values': [{'value': v, 'outlets': sorted(o)} for v, o in sorted(vals.items())]})
    n = story['independent_outlets']
    label = 'عدة جهات مستقلة (3 أو أكثر)' if n >= 3 else 'جهتان'
    return {'story_id': story['id'], 'title': story['title'], 'independent_outlets': n, 'label': label,
            'number_conflicts': conflicts, 'denial_mentioned_in': denial_items[:5],
            'note': 'عدد الجهات يعني كام جهة نشرت. لا يعني صحة الخبر.'}


def main():
    path = os.path.join(g.MEM, 'derived', 'stories.json')
    if not os.path.exists(path):
        raise SystemExit('run link.py first')
    stories = json.load(open(path, encoding='utf-8'))['stories']
    titles = {}
    for f in sorted(os.listdir(g.ITEMS)):
        if f.endswith('.jsonl'):
            for line in open(os.path.join(g.ITEMS, f), encoding='utf-8'):
                if line.strip():
                    r = json.loads(line); titles[r['id']] = r['title']
    res = [verify_story(s, titles) for s in stories]
    flagged = [r for r in res if r['number_conflicts'] or r['denial_mentioned_in']]
    g.write_json(os.path.join(g.MEM, 'derived', 'verification.json'), {'schema': 1, 'stories': res, 'flagged': len(flagged)})
    print(json.dumps({'stories': len(res), 'number_conflicts': sum(1 for r in res if r['number_conflicts']), 'denials': sum(1 for r in res if r['denial_mentioned_in'])}, ensure_ascii=False))


if __name__ == '__main__':
    main()
