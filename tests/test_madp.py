"""Offline smoke tests for MADP. The CI base image may lack optional sklearn."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import madp_engine as model
from madp_scenario import scenario, simulate


def bars(n=890):
    rng = np.random.default_rng(42)
    c = 100*np.exp(rng.normal(0,.022,n).cumsum())
    return pd.DataFrame(dict(c=c,o=c,h=c*1.01,l=c*.99,v=rng.integers(10,10000,n)),
                        index=pd.bdate_range('2022-01-03',periods=n))


class TestMadp(unittest.TestCase):
    def test_similarity_window_and_distances(self):
        from madp_patterns import matches, dtw
        x=np.array([0.,1.,1.,2.,3.])
        y=np.array([0.,1.,2.,2.,3.])
        self.assertEqual(dtw(x,y),0.)
        self.assertEqual(dtw(x,y,0),1.)
        r = np.log(bars().c).diff().to_numpy()
        neighbors=matches(r,630)
        for row in neighbors:
            self.assertTrue(np.all(row[630:]+20 <= np.arange(630,len(r))[:,None]-20))
            self.assertEqual(len(set(row[-1])),100)

    def test_volatility_is_causal(self):
        from madp_patterns import volatility
        r = np.log(bars().c).diff().to_numpy()
        s = volatility(r)
        self.assertTrue(np.all(s[252:]>0))
        np.testing.assert_allclose(s[:751],volatility(r[:751]),equal_nan=True)
        self.assertFalse(np.allclose(s[252:,0],s[252:,1]))

    def test_market_hours(self):
        from madp_market import parse
        from datetime import datetime, timedelta, timezone
        from zoneinfo import ZoneInfo
        for sym,ccy,zone,h,m in [('THYAO.IS','TRY','Europe/Istanbul',18,30),
                                 ('NVDA','USD','America/New_York',16,20)]:
            now=datetime(2026,12,16,h,m,tzinfo=ZoneInfo(zone))
            ts=[int((now-timedelta(days=i,hours=5)).timestamp()) for i in range(759,-1,-1)]
            chart=dict(meta=dict(symbol=sym,currency=ccy,regularMarketPrice=1.,regularMarketTime=ts[-1]),
                       timestamp=ts,indicators={'quote':[{k:[1.]*760 for k in ('open','high','low','close','volume')}]})
            a,q=parse(chart,sym,now-timedelta(minutes=1))
            b,_=parse(chart,sym,now)
            self.assertEqual(len(a['d']),759)
            self.assertEqual(len(b['d']),760)
            self.assertEqual(q['t'],ts[-1])
            chart['meta']['currency']='XXX'
            with self.assertRaises(ValueError):
                parse(chart,sym,now)

    def test_matrix_rows(self):
        s=model.states(np.array([-2,-1.5,-.5,.5,1.5,2]))
        np.testing.assert_array_equal(s,[0,1,2,2,3,4])
        counts,p=model.transition(s)
        self.assertEqual(counts.sum(),5)
        self.assertTrue((p>=0).all())
        np.testing.assert_allclose(p.sum(1),1)
        self.assertIsNone(simulate(s,np.arange(1,7),p))

    def test_cumulative_horizon_not_last_bar(self):
        f,y,_=model.targets(np.array([100,120,115,90]),np.ones(4)*.01,2)
        np.testing.assert_array_equal(y,[2,0,-1,-1])
        self.assertAlmostEqual(f[0],np.log(1.15))

    def test_count_lag(self):
        p,n=model.conditional(np.zeros(280,int),np.zeros(280,int),5,np.full((280,3),1/3),5,7)
        self.assertEqual(n[model.START+4],0)
        self.assertEqual(n[model.START+5],1)
        self.assertEqual(n[-1],7)
        np.testing.assert_allclose(p.sum(1),1)

    def test_locks_and_costs(self):
        frame=bars(8)
        frame['c']=[10,11,11,11,9.9,10,10,10]
        frame['l']=frame['h']=frame.c
        cal=frame.index.to_numpy(dtype='datetime64[D]').astype(int)
        sc=scenario(frame,None,np.array([0,1]),np.tile([.1,.1,.8],(8,1)),2,True,cal)
        self.assertEqual([sc[k] for k in ('trades','rejected','delayed')],[1,1,1])
        self.assertAlmostEqual(sc['net']['base'],(10/11)*.998**2-1)

    def test_ensemble_waits(self):
        a,b=np.tile([.1,.2,.7],(800,1)),np.tile([.7,.2,.1],(800,1))
        q,w=model.combine([a,b],np.full(800,2),10)
        np.testing.assert_allclose(q[model.FIRST+9],[.4,.2,.4])
        self.assertGreater(w[model.FIRST+10,0],.5)

    def test_anchor_takes_the_floor_and_overlap_slows_learning(self):
        a,b,c=(np.tile(v,(800,1)) for v in ([.1,.2,.7],[.7,.2,.1],[.3,.4,.3]))
        y=np.full(800,2)
        _,w=model.combine([a,b,c],y,10,anchor=1)
        np.testing.assert_allclose(w[model.FIRST],[.85/3,.85/3+.15,.85/3])
        self.assertGreaterEqual(w[:,1].min(),.15-1e-12)
        _,fast=model.combine([a,b,c],y,10)
        _,slow=model.combine([a,b,c],y,10,overlap=True)
        self.assertGreater(fast[-1,0],slow[-1,0])
        self.assertGreater(slow[-1,0],slow[-1,2])

    @unittest.skipUnless(importlib.util.find_spec('sklearn'),'optional ML dependencies')
    def test_panel_is_causal_and_keeps_the_liquid_top(self):
        import madp_panel as panel
        rng=np.random.default_rng(7)
        raws,cut={},19800
        for i in range(14):
            n=900-10*i
            c=100*np.exp(rng.normal(0,.02,n).cumsum())
            v=rng.integers(1000,5000,n).astype(float)*(i+1)
            raws[f'S{i}']=dict(d=list(range(19000+10*i,19000+10*i+n)),c=c,v=v)
        def build(shift):
            out={}
            for k,r in raws.items():
                later=np.array(r['d'])>=cut
                c=r['c'].copy()
                if shift:
                    c[later]*=np.linspace(1,3,later.sum())
                out[k]=panel.stock(dict(d=r['d'],o=c,h=c*1.01,l=c*.99,c=c,v=r['v'],craw=c))
            return out
        data,moved=build(False),build(True)
        if True:
            for src in (data,):
                cal=np.unique(np.concatenate([x['day'] for x in src.values()]))
                codes,keep=panel.universe(src,cal,8)
                self.assertTrue((keep.sum(0)<=8).all())
                # The largest traded value wins the cut on every session where it is warm.
                self.assertTrue(keep[codes.index('S13')][cal>=data['S13']['day'][panel.WARM]].all())
            for h in (1,5):
                outs=[]
                for src in (data,moved):
                    cal=np.unique(np.concatenate([x['day'] for x in src.values()]))
                    codes,keep=panel.universe(src,cal,8)
                    rows,predicted,_=panel.predictions(src,cal,codes,keep,h)
                    outs.append((rows,predicted))
                (a,pa),(b,pb)=outs
                ea,eb=a['day']<cut,b['day']<cut
                self.assertTrue(pa[ea].any())
                np.testing.assert_array_equal(a['day'][ea],b['day'][eb])
                np.testing.assert_array_equal(pa[ea],pb[eb])
                np.testing.assert_allclose(a['panel'][ea],b['panel'][eb],rtol=0,atol=1e-10)
                np.testing.assert_allclose(a['panel'].sum(1),1)

    def test_pooled_test_averages_stocks_per_date(self):
        acc={}
        rng=np.random.default_rng(3)
        for i in range(80):
            # final (last model) beats base by 0.01 on every date; v1 equals base.
            rows=np.full((3,15),.67)+rng.normal(0,.01,(3,15))
            rows[:,-1]=rows[:,0]-.01
            rows[:,9]=rows[:,0]
            acc[f'2025-{1+i//28:02d}-{1+i%28:02d}']=[rows.sum(0),3]
        r=model.pooled(acc,1)
        self.assertEqual((r['days'],r['stocks'],r['rows']),(80,3,240))
        self.assertAlmostEqual(r['brier'][0]-r['brier'][-1],.01,places=6)
        self.assertGreater(r['t'][-1],10)
        self.assertIsNone(r['t'][0])
        self.assertIsNone(model.pooled({},1))
        few=model.pooled(dict(list(acc.items())[:10]),1)
        self.assertIsNone(few['t'][-1])
        model.adjust_pooled({'BIST':[r],'ABD':[few]})
        self.assertLess(r['q'],.001)
        self.assertEqual(len(r['qModels']),15)

    @unittest.skipUnless(importlib.util.find_spec('threadpoolctl'),'optional MADP dependencies')
    def test_lost_detail_keeps_the_published_pair(self):
        """A run commits its index and stops before publishing: index of the 25th, detail only of the 24th."""
        from madp_merge import merge
        put = lambda p, d: (p.parent.mkdir(parents=True, exist_ok=True), p.write_text(json.dumps(d)))
        for version, want in (('madp@4', (0, 0, 1)), ('madp@3', (0, 0, 0))):
            with tempfile.TemporaryDirectory() as t:
                build, pub = Path(t) / 'b', Path(t) / 'p' / 'madp'
                put(build / 'madp.json', {'version': 'madp@4', 'companies': {'A': {'d': '2026-12-25', 'n': 2}, 'B': {'d': '2026-12-25'}}})
                put(pub.parent / 'madp.json', {'version': version, 'companies': {'A': {'d': '2026-12-24', 'n': 1}, 'B': {'d': '2026-12-23'}}})
                for c in 'AB':                       # B's published pair does not agree: not used
                    put(pub / f'{c}.json', {'version': version, 'date': '2026-12-24'})
                self.assertEqual(merge(build, pub), want)
                got = json.loads((build / 'madp.json').read_text())['companies']
                self.assertEqual(got['A'], {'d': '2026-12-24', 'n': 1} if want[2] else {'d': '2026-12-25', 'n': 2})
                self.assertEqual(got['B']['d'], '2026-12-25')
                self.assertEqual((build / 'madp' / 'A.json').exists(), bool(want[2]))
                self.assertFalse((build / 'madp' / 'B.json').exists())

    def test_index_row_and_publish_merge(self):
        import json,tempfile
        from madp import index_row
        from madp_merge import merge
        c=dict(market='BIST',date='2026-12-16',rows=900,horizons=[dict(forecasts=[[.3,.3,.4]]*14+[[.2,.3,.5]],
               test=dict(brier=[.67]+[.66]*14,p=.04))]*5)
        r=index_row(c)
        self.assertEqual(r['h'][0][:6],[200,300,500,300,300,400])
        self.assertAlmostEqual(r['h'][0][6],.01)
        with tempfile.TemporaryDirectory() as tmp:
            build,pub=Path(tmp)/'build',Path(tmp)/'pub'
            (build/'madp').mkdir(parents=True); pub.mkdir()
            day=dict(d='2026-12-16')
            (build/'madp.json').write_text(json.dumps(dict(version='madp@4',companies={k:day for k in 'ABCE'})))
            put=lambda p,v,d: p.write_text(json.dumps(dict(version=v,date=d)))
            put(build/'madp'/'A.json','madp@4','2026-12-16')
            put(pub/'A.json','madp@4','2026-12-15')     # build matches the index: kept
            put(pub/'B.json','madp@4','2026-12-16')     # missing in the build: restored
            put(pub/'C.json','madp@3','2026-12-16')     # other version: not restored
            put(pub/'D.json','madp@4','2026-12-16')     # left the index: not restored
            put(build/'madp'/'E.json','madp@4','2026-12-17')  # matches neither: removed
            put(pub/'E.json','madp@4','2026-12-15')
            self.assertEqual(merge(build,pub),(1,1,0))
            self.assertEqual(sorted(p.name for p in (build/'madp').iterdir()),['A.json','B.json'])
            self.assertEqual(json.loads((build/'madp'/'A.json').read_text())['date'],'2026-12-16')

    def test_us_ticker_with_a_bist_code_is_left_out(self):
        import argparse,tempfile
        import madp,madp_market
        b=bars(800)
        bar=dict(d=(b.index.values.astype('datetime64[D]').astype(int)).tolist(),
                 **{k:b[k].tolist() for k in 'ohlcv'})
        seen=[]
        saved=(madp.cached,madp_market.collect,madp_market.us_universe)
        madp.cached=lambda path:{'LILAK':dict(bar),'THYAO':dict(bar)}
        madp_market.us_universe=lambda:(['LILAK','AAPL'],'test')
        madp_market.collect=lambda bist,us,workers=3:(seen.extend(us) or {c:dict(bar) for c in us},{},None)
        try:
            with tempfile.NamedTemporaryFile() as f:
                args=argparse.Namespace(csv=None,cache=Path(f.name),live=True,symbols=None,workers=1,cutoff=None,archive=None)
                queue,skipped,_,_,_,_=madp.inputs(args,argparse.ArgumentParser(),{})
        finally:
            madp.cached,madp_market.collect,madp_market.us_universe=saved
        self.assertEqual(seen,['AAPL'])
        self.assertEqual(sorted((q[0],q[2]) for q in queue),[('AAPL','ABD'),('LILAK','BIST'),('THYAO','BIST')])
        self.assertEqual(skipped,{'LILAK.US':'same code as a BIST stock'})

    def test_partial_download_keeps_the_previous_market(self):
        import argparse,tempfile
        import madp,madp_market
        b=bars(800)
        bar=dict(d=(b.index.values.astype('datetime64[D]').astype(int)).tolist(),**{k:b[k].tolist() for k in 'ohlcv'})
        us=[f'U{i}' for i in range(10)]
        saved=(madp.cached,madp_market.collect,madp_market.us_universe)
        madp.cached=lambda path:{}
        madp_market.us_universe=lambda:(us,'test')
        madp_market.collect=lambda bist,codes,workers=3:({c:dict(bar) for c in codes},{},None)
        try:
            with tempfile.NamedTemporaryFile() as f:
                args=argparse.Namespace(csv=None,cache=Path(f.name),live=True,symbols=None,workers=1,cutoff=None,archive=None)
                fresh=lambda last:madp.inputs(args,argparse.ArgumentParser(),
                    dict(version=madp.VERSION,markets={'ABD':dict(stocks=last)},companies={'LILAK':dict(m='BIST')}))[3]
                self.assertEqual(fresh(11),{'ABD'})
                self.assertEqual(fresh(12),set())          # 10 of 12 is below 90%
        finally:
            madp.cached,madp_market.collect,madp_market.us_universe=saved

    @unittest.skipUnless(importlib.util.find_spec('sklearn'),'optional ML dependencies')
    def test_future_changes_do_not_change_forecasts(self):
        from threadpoolctl import threadpool_limits
        a=bars()
        b=a.copy()
        b.iloc[801:,:4]*=np.linspace(.5,2,len(a)-801)[:,None]
        with threadpool_limits(limits=1):
            xa,xb=model.features(a),model.features(b)
            for h in model.HORIZONS:
                pa=model.predict(a,xa,h)[0]
                pb=model.predict(b,xb,h)[0]
                np.testing.assert_allclose(pa[630:801],pb[630:801],rtol=0,atol=1e-10)
                self.assertTrue((pa>=0).all())
                np.testing.assert_allclose(pa.sum(2),1)
