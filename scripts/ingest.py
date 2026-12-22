#!/usr/bin/env python3
"""يسحب أخبار مرصد العامة (نسخة قراءة فقط) ويحفظها في الذاكرة عبر البوابة."""
import hashlib, json, os, sys, time, urllib.request, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gateway as g

BASE = os.environ.get('MIRSAD_DATA', 'https://elsayedabosama1-cmyk.github.io/mirsad-news/data/')
UA = {'User-Agent': 'mersad-memory/1 (read-only)'}


def fetch(name):
    for i in range(3):
        try:
            req = urllib.request.Request(BASE + name + '?t=' + str(int(time.time())), headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if i == 2:
                raise SystemExit(f'fetch failed {name}: {e}')
            time.sleep(3 * (i + 1))


def fetch_optional(name):
    """ملف اختياري: لو مش موجود (404) نرجّع None بدل ما نفشل التشغيل.

    mirsad شال data/sources.json و data/sources_status.json يوم 2026-12-09،
    فالسكربت لازم يشتغل من غيرهم بدل ما يقع كل تشغيل.
    """
    try:
        req = urllib.request.Request(BASE + name + '?t=' + str(int(time.time())), headers=UA)
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.loads(r.read().decode('utf-8'))
    except Exception:
        return None


def sources_from_items(items):
    """سجل مصادر مشتق من أخبار مرصد نفسها (src/cat) لما sources.json مش منشور."""
    out, seen = [], set()
    for it in items:
        name = (it.get('src') or '').strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append({
            'id': 'src-' + hashlib.sha1(name.encode('utf-8')).hexdigest()[:10],
            'name': name, 'cat': it.get('cat') or '', 'mode': 'auto', 'active': True,
        })
    return out


def has_summary(body):
    """الملخص الحقيقي: نص غير سطر المصدر."""
    b = re.sub(r'^\s*المصدر:.*$', '', body or '', flags=re.M).strip()
    return len(b) > 40


def to_record(it, now_ms):
    t = (it.get('t') or '').strip()
    rec = {
        'id': str(it.get('id', '')), 'title': t, 'outlet': (it.get('src') or '').strip() or 'غير معروف',
        'published_at': int(it.get('at') or 0), 'first_seen': now_ms, 'schema': g.SCHEMA,
        'url': it.get('srcUrl') or '', 'cat': it.get('cat') or '', 'has_image': bool(it.get('img')),
        'has_summary': has_summary(it.get('b')), 'by': 'auto' if it.get('auto') else 'manual',
    }
    return {k: v for k, v in rec.items() if v != '' or k in g.REQUIRED}


def main():
    now_ms = int(time.time() * 1000)
    news = fetch('news.json')
    items = news.get('news', [])
    if not isinstance(items, list) or not items:
        raise SystemExit('news.json has no items, refusing to write')
    srcs_doc = fetch_optional('sources.json')
    srcs = (srcs_doc or {}).get('sources') or sources_from_items(items)
    status = fetch_optional('sources_status.json') or {}
    recs = [to_record(i, now_ms) for i in items]
    before = len(g.known_ids())
    added, dups, rejects = g.write_items(recs)
    total, problems = g.audit()
    if problems:
        print('AUDIT PROBLEMS:', problems[:10]); sys.exit(1)
    ok = {s.get('id'): s.get('ok') for s in status.get('sources', [])}
    reg = [{'id': s.get('id'), 'name': s.get('name'), 'cat': s.get('cat'), 'mode': s.get('mode'), 'active': s.get('active'),
            'ok_last_run': ok.get(s.get('id'))} for s in srcs if not g.DENY.search(s.get('name') or '')]
    g.write_json(os.path.join(g.MEM, 'sources.json'), {'schema': g.SCHEMA, 'sources': reg})
    state = {'schema': g.SCHEMA, 'last_run_ms': now_ms, 'source_items_seen': len(items), 'added_last_run': added,
             'duplicates_last_run': dups, 'rejected_last_run': len(rejects), 'total_items': total, 'total_before': before}
    g.write_json(os.path.join(g.MEM, 'state.json'), state)
    if rejects:
        g.write_json(os.path.join(g.MEM, 'rejects.json'), {'at': now_ms, 'items': rejects[:200]})
    print(json.dumps(state))


if __name__ == '__main__':
    main()
