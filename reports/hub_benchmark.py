"""National weekly adaptation. Run after restoring the pinned Hub archives."""
from benchmark import A, OUT, baselines, pd, np
import pymc as pm
import arviz as az

def dynamic(y):
    # Marginal initial state for one series. No cross-country pooling.
    with pm.Model():
        sigma = pm.HalfNormal("sigma",.2*np.sqrt(7))
        b = pm.Flat("b",shape=len(y),initval=np.log(y+.5))
        pm.Potential("start",pm.logp(pm.Normal.dist(0,5),b[0]))
        pm.Potential("step",pm.logp(pm.Normal.dist(0,sigma),b[1:]-b[:-1]).sum())
        pm.Poisson("cases",mu=pm.math.exp(b),observed=y.astype(int))
        fit=pm.sample(draws=1000,tune=750,chains=4,cores=1,init="adapt_diag",
                      target_accept=.95,progressbar=False,random_seed=42,
                      compute_convergence_checks=False)
    d=az.summary(fit,var_names=['sigma','b'],kind='diagnostics',round_to='none')
    rng=np.random.default_rng(43)
    state=np.asarray(fit.posterior['b'])[...,-1].ravel()
    vol=np.asarray(fit.posterior['sigma']).ravel()
    sims=rng.poisson(np.exp(state[:,None]+np.cumsum(vol[:,None]*rng.normal(size=(len(vol),3)),1)))
    return sims,dict(rhat=d.r_hat.max(),bulk=d.ess_bulk.min(),tail=d.ess_tail.min(),
                      divergences=int(fit.sample_stats.diverging.sum().item()))


def run(task):
    covid=task=='covid'
    rows,diags=[],[]
    if covid:
        raw=pd.read_csv(A/'hub/data-truth/truth-Incident Cases.csv',dtype={'location':str})
        s=raw[raw.location=='US'].set_index('date').value
        s.index=pd.to_datetime(s.index)
        truth=s.sort_index().asfreq('D').resample('W-SAT').sum(min_count=7).dropna()
        dates=pd.date_range('2021-07-05','2021-09-20',freq='W-MON')
    else:
        df=pd.read_parquet(A/'rsv/target-data/time-series.parquet')
        df=df[(df.location=='US') & (df.target=='wk inc rsv hosp')].copy()
        for name in ['target_end_date','as_of']:
            df[name]=pd.to_datetime(df[name])
        def vintage(t):
            v=df.loc[df.as_of<=t,'as_of'].max()
            return df[df.as_of==v].set_index('target_end_date').observation.sort_index(),v
        truth,_=vintage(pd.Timestamp('2026-05-31'))
        dates=pd.date_range('2026-01-03','2026-03-28',freq='W-SAT')
    export=OUT/'data-processed'/'EpiWarn-Dynamic'
    export.mkdir(exist_ok=True,parents=True)
    for t in dates:
        stamp=str(t.date())
        if covid:
            hist=truth.loc[:t]
            vintage_date='revised'
            ref=pd.read_csv(A/f'hub/data-processed/COVIDhub-ensemble/{stamp}-COVIDhub-ensemble.csv',dtype={'location':str})
            ref=ref[(ref.location=='US') & (ref['type']=='quantile') & (ref['quantile']==.5) & ref.target.str.endswith('inc case')]
        else:
            hist,vintage_date=vintage(t-pd.Timedelta(days=3))
            ref=pd.read_csv(A/f'rsv/model-output/RSVHub-ensemble/{stamp}-RSVHub-ensemble.csv',dtype={'location':str})
            ref=ref[(ref.location=='US') & (ref.output_type=='quantile') & (ref.output_type_id==.5) & (ref.target=='wk inc rsv hosp')]
        hist=hist.iloc[-52:]
        assert len(hist)==52 and hist.index.to_series().diff().dropna().eq(pd.Timedelta(days=7)).all()
        assert hist.min()>=0 and hist.notna().all()
        y=hist.to_numpy(float)
        print(task,stamp,hist.index[-1],flush=True)
        sim,diag=dynamic(y)
        diags.append(dict(origin=stamp,**diag))
        base=baselines(y)
        formatted=[]
        for h in (1,2):
            j=h-1 if covid else h
            end=hist.index[-1]+pd.Timedelta(weeks=j+1)
            match=ref[ref.target_end_date.eq(str(end.date()))]
            assert len(match)==1,(stamp,end,ref)
            med=np.median(sim[:,j])
            rows.append(dict(origin=stamp,horizon=h,end=end,cutoff=hist.index[-1],vintage=vintage_date,
                             truth=truth.loc[end],ensemble=match.value.item(),dynamic=med,
                             **{k:v[j] for k,v in base.items()}))
            if covid:
                for q in ['NA',.025,.1,.25,.5,.75,.9,.975]:
                    formatted.append(dict(forecast_date=stamp,target=f'{h} wk ahead inc case',
                        target_end_date=str(end.date()),location='US',type='point' if q=='NA' else 'quantile',
                        quantile=q,value=med if q=='NA' else np.quantile(sim[:,j],q)))
        if covid:
            pd.DataFrame(formatted).to_csv(export/f'{stamp}-EpiWarn-Dynamic.csv',index=False)
        pd.DataFrame(rows).to_csv(OUT/f'{task}.csv',index=False)
        pd.DataFrame(diags).to_csv(OUT/f'{task}_diagnostics.csv',index=False)

if __name__=='__main__':
    import sys
    run(sys.argv[1])
