import sys, os, json, random, shutil, re, datetime as dt
from collections import Counter
import pandas as pd
random.seed(2433)
SRC, TABLES, LAKE = sys.argv[1], sys.argv[2], sys.argv[3]
if os.path.exists(LAKE): shutil.rmtree(LAKE)
P = lambda *a: os.path.join(LAKE, *a)
for d in ['raw/kaggle','raw/reviews','raw/logs','cleaned/tables','cleaned/descriptions','cleaned/reviews','curated']:
    os.makedirs(P(d), exist_ok=True)
T = {f[:-4]: pd.read_csv(os.path.join(TABLES, f), encoding='utf-8-sig') for f in os.listdir(TABLES) if f.endswith('.csv')}
LOAD = '2026-11-15'

# raw/kaggle: original files, unchanged
shutil.copy(os.path.join(SRC,'154b486e-netflix_movies_detailed_up_to_2025.csv'), P('raw/kaggle','netflix_movies_detailed_up_to_2025.csv'))
shutil.copy(os.path.join(SRC,'ee6130fd-netflix_tv_shows_detailed_up_to_2025.csv'), P('raw/kaggle','netflix_tv_shows_detailed_up_to_2025.csv'))

# cleaned/descriptions + CONTENT_ASSET
asset = []
for i, r in enumerate(T['CONTENT'].itertuples(), 1):
    path = f'cleaned/descriptions/content_{r.Content_Id}.txt'
    open(P(path), 'w', encoding='utf-8').write(f'{r.Name}\n\n{r.Description}\n')
    asset.append(dict(Asset_Id=i, Content_Id=r.Content_Id, Asset_Type='Description', File_Path=path, File_Format='txt', Load_Date=LOAD))

# reviews: raw export (JSON lines, as the app sends them) -> cleaned text files + REVIEW table
POS = ['Loved it. The story kept me watching until the end.', 'Great acting and a strong ending. I would watch it again.',
       'Really fun to watch with my family. The pace was good.', 'One of the best I have seen this year. Highly recommend.']
MID = ['It was okay. Some parts were slow but the ending was good.', 'Not bad, but I expected more from the story.']
NEG = ['Too long and a bit boring. I almost stopped watching.', 'The story was confusing and the ending was weak.']
W = T['WATCH_HISTORY']; R = T['RATING']; C = T['CONTENT'].set_index('Content_Id')
pairs = W.drop_duplicates(['Profile_Id','Email','Content_Id']).head(8)
raw_lines, review = [], []
for k, w in enumerate(pairs.itertuples(), 1):
    rr = R[(R.Profile_Id==w.Profile_Id)&(R.Email==w.Email)&(R.Content_Id==w.Content_Id)]
    score = int(rr.Score.iloc[0]) if len(rr) else random.randint(1,5)
    text = random.choice(POS if score>=4 else MID if score==3 else NEG)
    day = (pd.Timestamp(w.End_Time) + pd.Timedelta(hours=random.randint(1,30))).strftime('%Y-%m-%d %H:%M:%S')
    raw_lines.append(json.dumps({'user_email': w.Email, 'profile_no': int(w.Profile_Id), 'title': C.loc[w.Content_Id,'Name'],
                                 'stars': score, 'text': text, 'submitted_at': day}, ensure_ascii=False))
    path = f'cleaned/reviews/review_{k}.txt'
    open(P(path),'w',encoding='utf-8').write(text+'\n')
    review.append(dict(Review_Id=k, Profile_Id=w.Profile_Id, Email=w.Email, Content_Id=w.Content_Id, File_Path=path, Review_Date=day[:10]))
open(P('raw/reviews','reviews_2026-11.jsonl'),'w',encoding='utf-8').write('\n'.join(raw_lines)+'\n')

# raw/logs: clickstream events that match WATCH_HISTORY and the recommendation interactions
ev = []
for w in W.itertuples():
    base = dict(user_email=w.Email, profile_no=int(w.Profile_Id), content_id=int(w.Content_Id),
                season=None if pd.isna(w.Season_Id) else int(w.Season_Id), episode=None if pd.isna(w.Episode_Id) else int(w.Episode_Id))
    ev.append(dict(base, event='play', ts=w.Start_Time, device=random.choice(['TV','Phone','Laptop'])))
    ev.append(dict(base, event='complete' if w.Completed else 'stop', ts=w.End_Time, progress=int(w.Progress)))
rec = T['RECOMMENDATION'].set_index('Rec_Id')
for i in T['RECOMMENDATION_INTERSECTION'].itertuples():
    r = rec.loc[i.Rec_Id]
    ev.append(dict(user_email=r.Email, profile_no=int(r.Profile_Id), content_id=int(r.Content_Id), rec_id=int(i.Rec_Id),
                   event='rec_'+i.Intersec_Type.lower(), ts=i.Intersec_Date))
ev.sort(key=lambda e: e['ts'])
open(P('raw/logs','events_2026-09_to_11.json'),'w',encoding='utf-8').write(json.dumps(ev, indent=1, ensure_ascii=False))

# curated: simple word-list sentiment on reviews + top keywords from descriptions
good = {'loved','great','strong','fun','good','best','recommend','again'}
bad = {'boring','long','confusing','weak','slow','stopped','expected','not'}
stop = set('a an the of to and in on is are was for with by his her their its from at as that this most between finally after years who when after be has have he she they them into while must will can out up all one an'.split())
ins = []
rv = pd.DataFrame(review)
for cid, g in rv.groupby('Content_Id'):
    scores = []
    for f in g.File_Path:
        words = re.findall(r"[a-z]+", open(P(f),encoding='utf-8').read().lower())
        p, n = sum(x in good for x in words), sum(x in bad for x in words)
        scores.append(0 if p+n==0 else (p-n)/(p+n))
    words = [x for x in re.findall(r"[a-z]+", str(C.loc[cid,'Description']).lower()) if x not in stop and len(x)>3]
    ins.append(dict(Content_Id=cid, Avg_Sentiment=round(sum(scores)/len(scores),2),
                    Top_Keywords=', '.join(w for w,_ in Counter(words).most_common(3)), Review_Count=len(g), Updated_Date=LOAD))
pd.DataFrame(ins).to_csv(P('curated','content_insight.csv'), index=False, encoding='utf-8-sig')

# cleaned/tables: all relational tables, including the 3 new linking tables
for f in os.listdir(TABLES):
    if f.endswith('.csv'): shutil.copy(os.path.join(TABLES,f), P('cleaned/tables',f))
pd.DataFrame(asset).to_csv(P('cleaned/tables','CONTENT_ASSET.csv'), index=False, encoding='utf-8-sig')
rv.to_csv(P('cleaned/tables','REVIEW.csv'), index=False, encoding='utf-8-sig')
pd.DataFrame(ins).to_csv(P('cleaned/tables','CONTENT_INSIGHT.csv'), index=False, encoding='utf-8-sig')
print('assets', len(asset), 'reviews', len(review), 'events', len(ev), 'insights', len(ins))
