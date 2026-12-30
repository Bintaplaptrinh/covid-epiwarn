"""Recompute matched forecast errors and check the historical Hub export."""
from pathlib import Path
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parent/'comparison'
results = []
for task in ['pilot','covid','rsv']:
    df = pd.read_csv(root/f'{task}.csv')
    local = task == 'pilot'
    keys = (['code'] if local else []) + ['origin','horizon']
    assert not df.duplicated(keys).any()
    assert len(df)==(52 if local else (24 if task=="covid" else 26))
    if not local:
        diag=pd.read_csv(root/f'{task}_diagnostics.csv')
        assert set(df.origin)==set(diag.origin) and len(diag)==(12 if task=="covid" else 13)
        print(task,diag.rhat.max(),diag.bulk.min(),diag['tail'].min(),diag.divergences.sum())
    for h,g in df.groupby('horizon'):
        for name in ['static' if local else 'ensemble','dynamic','ARIMA','ETS','xLSTM']:
            error=g[name]-g.truth
            assert np.isfinite(error).all()
            scores=pd.DataFrame(dict(mae=error.abs(),mse=error**2))
            if local:
                scores=scores.groupby(g.code).mean()
            results.append(dict(task=task,horizon=h,model=name,n=len(g),mae=scores.mae.mean(),
                                rmse=np.sqrt(scores.mse.mean())))
    if task=='covid':
        for r in df.itertuples():
            export=root/'data-processed'/'EpiWarn-Dynamic'/f'{r.origin}-EpiWarn-Dynamic.csv'
            rows=pd.read_csv(export)
            block=rows[rows.target.eq(f'{r.horizon} wk ahead inc case')]
            q=block[block.type.eq('quantile')].sort_values('quantile')
            assert len(block)==8 and len(q)==7 and q.value.is_monotonic_increasing
            assert block.target_end_date.eq(r.end).all() and block.location.eq('US').all()
            assert block[block.type.eq('point')].value.item()==q[q['quantile'].eq(.5)].value.item()==r.dynamic
summary=pd.DataFrame(results)
summary.to_csv(root/'metrics.csv',index=False)
print(summary.round(2).to_string(index=False))
