import sys, os, json, pandas as pd
L = sys.argv[1]; T = lambda n: pd.read_csv(os.path.join(L,'cleaned/tables',n+'.csv'), encoding='utf-8-sig')
ok = True
def say(c, m):
    global ok; ok &= bool(c); print(('PASS ' if c else 'FAIL ') + m)
C = set(T('CONTENT').Content_Id); prof = set(map(tuple, T('PROFILE')[['Profile_Id','Email']].values))
for n in ['CONTENT_ASSET','REVIEW','CONTENT_INSIGHT','CONTENT_EXTERNAL_ID']:
    say(T(n).Content_Id.isin(C).all(), f'FK {n}(Content_Id) -> CONTENT')
say(all(tuple(x) in prof for x in T('REVIEW')[['Profile_Id','Email']].values), 'FK REVIEW(Profile_Id,Email) -> PROFILE')
for n in ['CONTENT_ASSET','REVIEW']:
    say(all(os.path.isfile(os.path.join(L,f)) for f in T(n).File_Path), f'{n}.File_Path files exist in the lake')
say(not T('CONTENT_ASSET').Asset_Id.duplicated().any() and not T('REVIEW').Review_Id.duplicated().any(), 'PK CONTENT_ASSET / REVIEW unique')
say(set(T('CONTENT_INSIGHT').Content_Id) == set(T('REVIEW').Content_Id), 'Every reviewed content has an insight row')
ev = json.load(open(os.path.join(L,'raw/logs/events_2026-09_to_11.json'), encoding='utf-8'))
say(all(e['content_id'] in C for e in ev), 'Log events point to valid Content_Id')
print('ALL PASS' if ok else 'SOME CHECKS FAILED')
