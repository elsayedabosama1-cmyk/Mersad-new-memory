#!/usr/bin/env python3
"""بوابة الكتابة الوحيدة لذاكرة مرصد المركزية.

القواعد:
- الكتابة بالإضافة فقط (append-only) في ملفات jsonl شهرية.
- منع التكرار بالمعرف.
- فحص المخطط قبل الحفظ، والعنصر المرفوض يتسجل في rejects ولا يُحفظ.
- لا يحفظ نص الخبر. فقط العنوان والرابط والجهة ووقت النشر وعلامات.
"""
import json, os, re, time, hashlib, datetime

SCHEMA = 1
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEM = os.path.join(ROOT, 'memory')
ITEMS = os.path.join(MEM, 'items')
CAIRO = 2 * 3600  # شهر الملف بتوقيت القاهرة الثابت (+2). الشهر للتنظيم فقط

# أسماء ممنوع تظهر في أي مخرج حسب أوامر المستخدم الدائمة
DENY = re.compile(r'رادار\s*مصر|عين\s*مصر|radar\s*misr|ain\s*misr', re.I)

REQUIRED = {'id': str, 'title': str, 'outlet': str, 'published_at': int, 'first_seen': int, 'schema': int}
OPTIONAL = {'url': str, 'cat': str, 'has_image': bool, 'has_summary': bool, 'by': str, 'norm': str}
_DIAC = re.compile(r'[\u0617-\u061A\u064B-\u0652\u0640]')
_PUNCT = re.compile(r'[^\w\s]', re.U)


def norm_title(t):
    """توحيد عربي بسيط: شيل التشكيل والتطويل، وحّد الألف والياء والتاء المربوطة، وشيل الترقيم."""
    t = _DIAC.sub('', t or '')
    t = re.sub('[إأآا]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
    t = _PUNCT.sub(' ', t.lower())
    return re.sub(r'\s+', ' ', t).strip()


def validate(rec):
    if not isinstance(rec, dict):
        return 'not an object'
    for k, ty in REQUIRED.items():
        if k not in rec:
            return f'missing {k}'
        if not isinstance(rec[k], ty) or isinstance(rec[k], bool) and ty is int:
            return f'bad type {k}'
    for k, v in rec.items():
        if k in REQUIRED:
            continue
        if k not in OPTIONAL:
            return f'unknown field {k}'
        if not isinstance(v, OPTIONAL[k]):
            return f'bad type {k}'
    if not rec['title'].strip():
        return 'empty title'
    if rec['schema'] != SCHEMA:
        return 'schema mismatch'
    if rec['published_at'] < 946684800000 or rec['published_at'] > (time.time() + 86400) * 1000:
        return 'published_at out of range'
    if DENY.search(rec['title']) or DENY.search(rec['outlet']):
        return 'denied name'
    if len(rec['title']) > 400:
        return 'title too long'
    return None


def month_file(published_ms):
    d = datetime.datetime.utcfromtimestamp(published_ms / 1000 + CAIRO)
    return os.path.join(ITEMS, d.strftime('%Y-%m') + '.jsonl')


def known_ids(items_dir=None):
    ids = set()
    d = items_dir or ITEMS
    if not os.path.isdir(d):
        return ids
    for f in sorted(os.listdir(d)):
        if f.endswith('.jsonl'):
            with open(os.path.join(d, f), encoding='utf-8') as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        ids.add(json.loads(line)['id'])
    return ids


def write_items(records):
    """يكتب السجلات الجديدة. يرجّع (added, duplicates, rejects)."""
    os.makedirs(ITEMS, exist_ok=True)
    seen = known_ids()
    added, dups, rejects = 0, 0, []
    buckets = {}
    for r in records:
        err = validate(r)
        if err:
            rejects.append({'id': r.get('id') if isinstance(r, dict) else None, 'why': err})
            continue
        if r['id'] in seen:
            dups += 1
            continue
        seen.add(r['id'])
        buckets.setdefault(month_file(r['published_at']), []).append(r)
    for path, recs in buckets.items():
        recs.sort(key=lambda x: (x['published_at'], x['id']))
        with open(path, 'a', encoding='utf-8') as fh:
            for r in recs:
                fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n')
                added += 1
    return added, dups, rejects


def audit():
    """فحص صحة: كل سطر صالح، ولا تكرار معرفات. يرجّع (total, problems)."""
    total, problems, seen = 0, [], set()
    if os.path.isdir(ITEMS):
        for f in sorted(os.listdir(ITEMS)):
            if not f.endswith('.jsonl'):
                continue
            with open(os.path.join(ITEMS, f), encoding='utf-8') as fh:
                for n, line in enumerate(fh, 1):
                    if not line.strip():
                        continue
                    try:
                        r = json.loads(line)
                    except Exception:
                        problems.append(f'{f}:{n} bad json'); continue
                    err = validate(r)
                    if err:
                        problems.append(f'{f}:{n} {err}')
                    if r.get('id') in seen:
                        problems.append(f'{f}:{n} duplicate id')
                    seen.add(r.get('id'))
                    total += 1
    return total, problems


def write_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write('\n')
    os.replace(tmp, path)
