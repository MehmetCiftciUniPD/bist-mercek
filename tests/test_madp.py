"""Offline smoke tests for MADP. The CI base image may lack optional sklearn."""
import importlib.util
import sys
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
        old_top=panel.TOP
        panel.TOP=8
        try:
            for src in (data,):
                cal=np.unique(np.concatenate([x['day'] for x in src.values()]))
                codes,keep=panel.universe(src,cal)
                self.assertTrue((keep.sum(0)<=8).all())
                # The largest traded value wins the cut on every session where it is warm.
                self.assertTrue(keep[codes.index('S13')][cal>=data['S13']['day'][panel.WARM]].all())
            for h in (1,5):
                outs=[]
                for src in (data,moved):
                    cal=np.unique(np.concatenate([x['day'] for x in src.values()]))
                    codes,keep=panel.universe(src,cal)
                    rows,predicted,_=panel.predictions(src,cal,codes,keep,h)
                    outs.append((rows,predicted))
                (a,pa),(b,pb)=outs
                ea,eb=a['day']<cut,b['day']<cut
                self.assertTrue(pa[ea].any())
                np.testing.assert_array_equal(a['day'][ea],b['day'][eb])
                np.testing.assert_array_equal(pa[ea],pb[eb])
                np.testing.assert_allclose(a['panel'][ea],b['panel'][eb],rtol=0,atol=1e-10)
                np.testing.assert_allclose(a['panel'].sum(1),1)
        finally:
            panel.TOP=old_top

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
