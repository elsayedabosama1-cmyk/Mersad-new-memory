#!/usr/bin/env python3
"""يطلّع 200 زوج عناوين لتقييم محرك الربط بشريا: 100 ربطهم المحرك و100 قريبين لكن مش مربوطين."""
import json, os, random, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gateway as g, link

items, stories = link.build()
by = {i['id']: i for i in items}
random.seed(7)
pairs = []
for s in random.sample(stories, min(100, len(stories))):
    a, b = s['items'][0], random.choice(s['items'][1:])
    pairs.append({'a': by[a['id']]['title'], 'b': by[b['id']]['title'], 'a_outlet': a['outlet'], 'b_outlet': b['outlet'], 'engine_says': 'same_story'})
linked = {m['id']: s['id'] for s in stories for m in s['items']}
sample = random.sample(items, min(700, len(items)))
cand = [(x, y) for x, y in itertools.combinations(sample, 2)
        if abs(x['published_at'] - y['published_at']) < link.WINDOW and len(x['_tok'] & y['_tok']) >= 2
        and not (x['id'] in linked and linked.get(x['id']) == linked.get(y['id']))]
random.shuffle(cand)
for x, y in cand[:100]:
    pairs.append({'a': x['title'], 'b': y['title'], 'a_outlet': x['outlet'], 'b_outlet': y['outlet'], 'engine_says': 'different'})
random.shuffle(pairs)
for n, p in enumerate(pairs, 1):
    p['n'] = n
os.makedirs(os.path.join(g.MEM, 'derived'), exist_ok=True)
g.write_json(os.path.join(g.MEM, 'derived', 'eval_pairs.json'), {'purpose': 'تقييم محرك الربط: هل كل زوج هو نفس الحدث؟ (تقييم بشري)', 'pairs': pairs})
print(len(pairs))
