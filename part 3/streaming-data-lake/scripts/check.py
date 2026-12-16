import sys, os, pandas as pd
D = sys.argv[1]; T = {f[:-4]: pd.read_csv(os.path.join(D, f), encoding='utf-8-sig') for f in os.listdir(D) if f.endswith('.csv')}
ok = True
def say(c, m):
    global ok; ok &= bool(c); print(('PASS ' if c else 'FAIL ') + m)
PK = dict(ACCOUNT=['Email'], ACCOUNT_ALIAS=['Alias_Id','Email'], PLAN=['Plan_Id'], SUBSCRIPTION=['Sub_Id'], PAYMENT=['Payment_Id'],
  PROFILE=['Profile_Id','Email'], CONTENT=['Content_Id'], MOVIE=['Content_Id'], TV_SERIES=['Content_Id'], SEASON=['Content_Id','Season_Id'],
  EPISODE=['Content_Id','Season_Id','Episode_Id'], GENRE=['Genre_Id'], CAST=['Cast_Id'], CLASSIFIED_AS=['Genre_Id','Content_Id'],
  FEATURES=['Cast_Id','Content_Id'], WATCH_HISTORY=['Profile_Id','Email','Watch_Id'], RATING=['Rating_Id'], RECOMMENDATION=['Rec_Id'],
  RECOMMENDATION_INTERSECTION=['Intersec_Id'], CONTENT_EXTERNAL_ID=['Content_Id'])
for t, k in PK.items():
    say(not T[t].duplicated(k).any() and T[t][k].notna().all().all(), f'PK {t}({",".join(k)})')
FK = [('ACCOUNT_ALIAS',['Email'],'ACCOUNT',['Email']), ('SUBSCRIPTION',['Email'],'ACCOUNT',['Email']), ('SUBSCRIPTION',['Plan_Id'],'PLAN',['Plan_Id']),
  ('PAYMENT',['Sub_Id'],'SUBSCRIPTION',['Sub_Id']), ('PROFILE',['Email'],'ACCOUNT',['Email']), ('MOVIE',['Content_Id'],'CONTENT',['Content_Id']),
  ('TV_SERIES',['Content_Id'],'CONTENT',['Content_Id']), ('SEASON',['Content_Id'],'TV_SERIES',['Content_Id']),
  ('EPISODE',['Content_Id','Season_Id'],'SEASON',['Content_Id','Season_Id']), ('CLASSIFIED_AS',['Genre_Id'],'GENRE',['Genre_Id']),
  ('CLASSIFIED_AS',['Content_Id'],'CONTENT',['Content_Id']), ('FEATURES',['Cast_Id'],'CAST',['Cast_Id']), ('FEATURES',['Content_Id'],'CONTENT',['Content_Id']),
  ('WATCH_HISTORY',['Profile_Id','Email'],'PROFILE',['Profile_Id','Email']), ('WATCH_HISTORY',['Content_Id'],'CONTENT',['Content_Id']),
  ('RATING',['Profile_Id','Email'],'PROFILE',['Profile_Id','Email']), ('RATING',['Content_Id'],'CONTENT',['Content_Id']),
  ('RECOMMENDATION',['Profile_Id','Email'],'PROFILE',['Profile_Id','Email']), ('RECOMMENDATION',['Content_Id'],'CONTENT',['Content_Id']),
  ('RECOMMENDATION_INTERSECTION',['Rec_Id'],'RECOMMENDATION',['Rec_Id']), ('CONTENT_EXTERNAL_ID',['Content_Id'],'CONTENT',['Content_Id'])]
for c, ck, p, pk in FK:
    child = T[c][ck].dropna(); parent = set(map(tuple, T[p][pk].values))
    bad = [r for r in map(tuple, child.values) if r not in parent]
    say(not bad, f'FK {c}({",".join(ck)}) -> {p}' + (f'  bad={bad[:3]}' if bad else ''))
W = T['WATCH_HISTORY']; ep = W[W.Season_Id.notna()]; mv = W[W.Season_Id.isna()]
say((W.Season_Id.isna() == W.Episode_Id.isna()).all(), 'XOR: Season_Id and Episode_Id both set or both empty')
say(mv.Content_Id.isin(T['MOVIE'].Content_Id).all(), 'XOR: movie rows point to MOVIE')
e = set(map(tuple, T['EPISODE'][['Content_Id','Season_Id','Episode_Id']].values))
say(all((int(a),int(b),int(c)) in e for a,b,c in ep[['Content_Id','Season_Id','Episode_Id']].values), 'XOR: episode rows point to EPISODE')
say((T['MOVIE'].Content_Id.isin(T['TV_SERIES'].Content_Id)).sum()==0 and len(T['MOVIE'])+len(T['TV_SERIES'])==len(T['CONTENT']), 'ISA disjoint and total')
S = T['SUBSCRIPTION'].copy(); S['End'] = pd.to_datetime(S.End_Date).fillna(pd.Timestamp('2099-01-01')); S['Start']=pd.to_datetime(S.Start_Date)
ov = any((g.sort_values('Start').Start.values[1:] < g.sort_values('Start').End.values[:-1]).any() for _, g in S.groupby('Email'))
say(not ov and (S[S.Status=='Active'].groupby('Email').size()<=1).all(), 'Rule: no overlapping / one active subscription per account')
act = S[S.Status=='Active'].merge(T['PLAN'], on='Plan_Id'); n = T['PROFILE'].groupby('Email').size()
say(all(n.get(r.Email,0) <= r.Max_Profiles for r in act.itertuples()), 'Rule: profiles <= Max_Profiles of current plan')
pc = T['SUBSCRIPTION'].merge(T['ACCOUNT'], on='Email').merge(T['PLAN'], on='Plan_Id', suffixes=('_acc','_plan'))
say((pc.Country_acc == pc.Country_plan).all(), 'Plan country matches account country')
say(not T['PLAN'].duplicated(['Plan_Name','Country']).any(), 'Rule: Plan_Name + Country unique')
say(not T['RATING'].duplicated(['Profile_Id','Email','Content_Id']).any(), 'One rating per profile per content')
print('\nALL PASS' if ok else '\nSOME CHECKS FAILED')
