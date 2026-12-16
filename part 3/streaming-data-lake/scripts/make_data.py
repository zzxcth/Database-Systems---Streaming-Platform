import sys, os, random, datetime as dt
import pandas as pd
random.seed(2433)
SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
mv = pd.read_csv(os.path.join(SRC, '154b486e-netflix_movies_detailed_up_to_2025.csv'))
tv = pd.read_csv(os.path.join(SRC, 'ee6130fd-netflix_tv_shows_detailed_up_to_2025.csv'))
def pick(df, n):
    df = df.dropna(subset=['title','cast','genres','description']).drop_duplicates('show_id')
    df = df[df.vote_count >= 50]
    return df.sort_values('popularity', ascending=False).drop_duplicates('title').head(n)
mv, tv = pick(mv, 60), pick(tv, 30)
D = lambda s: dt.date.fromisoformat(s)
def rdate(a, b):
    a, b = D(a), D(b); return a + dt.timedelta(days=random.randint(0, (b-a).days))
def rdt(a, b):
    d = rdate(a, b); return dt.datetime(d.year, d.month, d.day, random.randint(8, 23), random.choice([0,15,30,45]))

# ---------- content side (real data) ----------
content, movie, series, ext = [], [], [], []
genre_ids, cast_ids, classified, features = {}, {}, [], []
def age_rating(genres, is_tv):
    kid = any(g in genres for g in ['Animation','Family','Kids'])
    if is_tv: return 'TV-Y7' if kid else random.choice(['TV-PG','TV-14','TV-14','TV-MA'])
    return random.choice(['G','PG']) if kid else random.choice(['PG-13','PG-13','R'])
cid = 1
for is_tv, df in ((False, mv), (True, tv)):
    for _, r in df.iterrows():
        content.append(dict(Content_Id=cid, Name=r.title, Release_Date=r.date_added,
                            Description=r.description, Age_Rating=age_rating(r.genres, is_tv)))
        ext.append(dict(Content_Id=cid, Source_System='TMDb', External_Id=int(r.show_id),
                        Content_Type='TV' if is_tv else 'Movie'))
        if is_tv: series.append(dict(Content_Id=cid, Series_Status=random.choice(['Ongoing','Ended'])))
        else: movie.append(dict(Content_Id=cid, Duration=random.randint(85, 155)))
        for g in [x.strip() for x in r.genres.split(',') if x.strip()]:
            genre_ids.setdefault(g, len(genre_ids)+1); classified.append(dict(Genre_Id=genre_ids[g], Content_Id=cid))
        for c in [x.strip() for x in r.cast.split(',') if x.strip()][:5]:
            cast_ids.setdefault(c, len(cast_ids)+1); features.append(dict(Cast_Id=cast_ids[c], Content_Id=cid))
        cid += 1
genre = [dict(Genre_Id=v, Name=k) for k, v in genre_ids.items()]
cast = [dict(Cast_Id=v, Name=k) for k, v in cast_ids.items()]

# seasons / episodes (generated)
season, episode = [], []
rel = {c['Content_Id']: c['Release_Date'] for c in content}
for s in series:
    c = s['Content_Id']; start = D(rel[c])
    for sn in range(1, random.randint(1, 3)+1):
        sdate = start + dt.timedelta(days=365*(sn-1))
        season.append(dict(Content_Id=c, Season_Id=sn, Release_Date=sdate, Title=f'Season {sn}', Season_Num=sn))
        for en in range(1, random.randint(3, 6)+1):
            episode.append(dict(Content_Id=c, Season_Id=sn, Episode_Id=en,
                                Description=f'Season {sn}, episode {en} of the series.',
                                Release_Date=sdate + dt.timedelta(days=7*(en-1)),
                                Duration=random.randint(22, 60), Title=f'Episode {en}', Episode_Num=en))

# ---------- user side (generated) ----------
plan = []
pid = 1
for ctry, cur, prices in (('United States','USD',(7.99,17.99,24.99)), ('Taiwan','TWD',(270,330,390))):
    for name, price, mx in zip(('Basic','Standard','Premium'), prices, (1,2,4)):
        plan.append(dict(Plan_Id=pid, Plan_Name=name, Monthly_Price=price, Max_Profiles=mx, Currency=cur, Country=ctry)); pid += 1
firsts = ['emma','liam','olivia','noah','ava','ethan','mia','lucas','yuchen','weiting']
account = []
for i, f in enumerate(firsts):
    ctry = 'Taiwan' if i >= 7 else 'United States'
    account.append(dict(Email=f'{f}{random.randint(10,99)}@example.com', Pwd=f'hash_{random.getrandbits(40):010x}',
                        Country=ctry, Created_date=rdate('2023-01-01','2024-06-30')))
plans_by = {c: [p for p in plan if p['Country'] == c] for c in ('United States','Taiwan')}
subscription, payment = [], []
sid = pay = 1
TODAY = D('2026-11-15')
for a in account:
    start = a['Created_date']
    tiers = random.choice([[0],[1],[2],[0,1],[1,2]])        # some accounts upgrade
    for k, t in enumerate(tiers):
        p = plans_by[a['Country']][t]
        last = k == len(tiers)-1
        end = None if last else start + dt.timedelta(days=30*random.randint(3,8))
        subscription.append(dict(Sub_Id=sid, Start_Date=start, End_Date=end, Status='Active' if last else 'Ended',
                                 Email=a['Email'], Plan_Id=p['Plan_Id']))
        d, stop = start, (end or TODAY)
        while d < stop and len([x for x in payment if x['Sub_Id']==sid]) < 4:
            payment.append(dict(Payment_Id=pay, Pay_Date=d, Amount=p['Monthly_Price'],
                                Method=random.choice(['Credit Card','PayPal','Gift Card']), Status='Paid', Sub_Id=sid)); pay += 1
            d += dt.timedelta(days=30)
        a['_max'] = p['Max_Profiles']; a['_plan'] = p['Plan_Name']
        sid += 1; start = end
names = ['Mom','Dad','Kids','Alex','Sam','Jordan','Taylor','Chris']
profile = []
for a in account:
    lang = 'zh-TW' if a['Country']=='Taiwan' else 'en'
    for k in range(1, random.randint(1, a['_max'])+1):
        profile.append(dict(Profile_Id=k, Email=a['Email'], Profile_Name=names[k-1] if a['_max']>1 else a['Email'].split('@')[0].rstrip('0123456789').title(),
                            Language=lang))
alias = []
for k, a in enumerate(random.sample(account, 3)):
    user = a['Email'].split('@')[0]
    for j, src in enumerate(random.sample(['Website','App Store','Phone Bundle'], 2), 1):
        alias.append(dict(Alias_Id=j, Email=a['Email'], Source_System=src,
                          Original_Email=a['Email'] if j==1 else f'{user}.{src.split()[0].lower()}@example.net',
                          Load_Date=a['Created_date'] + dt.timedelta(days=j)))

# ---------- activity (5-10 test rows each) ----------
movie_ids = [m['Content_Id'] for m in movie]
ep_rows = episode
title = {c['Content_Id']: c['Name'] for c in content}
watch = []
for w in range(1, 11):
    p = random.choice(profile)
    st = rdt('2026-09-01','2026-11-10')
    if w % 2:   # movie
        c, s, e = random.choice(movie_ids), None, None
        length = next(m['Duration'] for m in movie if m['Content_Id']==c)
    else:       # episode
        ep = random.choice(ep_rows); c, s, e, length = ep['Content_Id'], ep['Season_Id'], ep['Episode_Id'], ep['Duration']
    prog = random.choice([25, 40, 60, 100, 100])
    watch.append(dict(Profile_Id=p['Profile_Id'], Email=p['Email'], Watch_Id=w, Start_Time=st,
                      End_Time=st + dt.timedelta(minutes=round(length*prog/100)), Progress=prog,
                      Completed=prog==100, Content_Id=c, Season_Id=s, Episode_Id=e))
# repeated viewing (UC5): same profile finishes the first movie the next day
first = next(x for x in watch if x['Season_Id'] is None)
first['Progress'], first['Completed'] = 40, False
st2 = first['Start_Time'] + dt.timedelta(days=1)
length = next(m['Duration'] for m in movie if m['Content_Id']==first['Content_Id'])
watch.append(dict(first, Watch_Id=11, Start_Time=st2, End_Time=st2+dt.timedelta(minutes=round(length*0.6)), Progress=100, Completed=True))
for x in watch:   # keep End_Time consistent with progress for first row
    if x is first:
        x['End_Time'] = x['Start_Time'] + dt.timedelta(minutes=round(length*0.4))
rating = []
for r, x in enumerate([w for w in watch if w['Completed']][:8], 1):
    rating.append(dict(Rating_Id=r, Score=random.randint(1,5), Date=(x['End_Time']).date(),
                       Profile_Id=x['Profile_Id'], Email=x['Email'], Content_Id=x['Content_Id']))
cgen = {}
for ca in classified: cgen.setdefault(ca['Content_Id'], []).append(ca['Genre_Id'])
gname = {g['Genre_Id']: g['Name'] for g in genre}
rec = []
for r in range(1, 11):
    w = random.choice(watch)
    g = random.choice(cgen[w['Content_Id']])
    cand = [c for c, gs in cgen.items() if g in gs and c != w['Content_Id']]
    c = random.choice(cand)
    rec.append(dict(Rec_Id=r, Rec_Date=(w['End_Time'] + dt.timedelta(days=1)).date(), Rec_Score=round(random.uniform(0.55, 0.98), 2),
                    Rec_Reason=f'Because you watched {title[w["Content_Id"]]} ({gname[g]})',
                    Profile_Id=w['Profile_Id'], Email=w['Email'], Content_Id=c))
inter = []
iid = 1
for r in rec[:6]:
    steps = random.choice([['Impression'], ['Impression','Click'], ['Impression','Click','Watch'], ['Impression','Dismiss']])
    t = dt.datetime.combine(r['Rec_Date'], dt.time(19, 0))
    for s in steps:
        inter.append(dict(Intersec_Id=iid, Intersec_Date=t, Intersec_Type=s, Rec_Id=r['Rec_Id'])); iid += 1
        t += dt.timedelta(minutes=random.randint(1, 10))

tables = dict(ACCOUNT=account, ACCOUNT_ALIAS=alias, PLAN=plan, SUBSCRIPTION=subscription, PAYMENT=payment,
              PROFILE=profile, CONTENT=content, MOVIE=movie, TV_SERIES=series, SEASON=season, EPISODE=episode,
              GENRE=genre, CAST=cast, CLASSIFIED_AS=classified, FEATURES=features, WATCH_HISTORY=watch,
              RATING=rating, RECOMMENDATION=rec, RECOMMENDATION_INTERSECTION=inter, CONTENT_EXTERNAL_ID=ext)
for n, rows in tables.items():
    df = pd.DataFrame(rows); df = df[[c for c in df.columns if not c.startswith('_')]]
    for c in ('Season_Id','Episode_Id'):
        if n=='WATCH_HISTORY': df[c]=df[c].astype('Int64')
    df.to_csv(os.path.join(OUT, f'{n}.csv'), index=False, encoding='utf-8-sig')
    print(f'{n:30s}{len(df):5d} rows')
