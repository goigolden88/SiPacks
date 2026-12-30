"""Сверка ответов игрока с верными: печатает только тему, цену и исход. python3 sverka.py <otvety.yaml>"""
import yaml,re,difflib,sys
n=lambda s:' '.join(re.sub(r'[^0-9a-zа-я ]',' ',str(s).lower().replace('ё','е')).split())
P='packs/raund-1/'; T=yaml.safe_load(open(P+'r01.yaml'))['themes']+yaml.safe_load(open(P+'r02.yaml'))['themes']
def fl(x): return [z for y in x for z in fl(y)] if isinstance(x,list) else ([] if x is None else [x])
R={(i,q.get('price',0) if i<7 else 0):q for i,t in enumerate(T,1) for q in t['questions']}
for a in yaml.safe_load(open(sys.argv[1])):
    k=(int(a['tema']),int(a['cena'])); q=R[k]; ok=[n(x) for x in fl([q.get('answer'),q.get('accept')])]; o=n(a.get('otvet') or '')
    r=max((difflib.SequenceMatcher(None,o,x).ratio() for x in ok),default=0)
    print(*k,'ВЕРНО' if o in ok else 'пусто' if not o else f'мимо {r:.2f}',a.get('uverennost'))
