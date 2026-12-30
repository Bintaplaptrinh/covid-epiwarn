"""Fit controls and score the registered SEA pilot using identical forecast keys."""
from benchmark import OUT, baselines, np, pd, panel_data
from epiwarn.pilot import CALENDAR, folds, weekly_training, OUT as pilot

DEST = OUT/'sea'
DEST.mkdir(exist_ok=True)
KEY = ['split','origin','code','horizon']
MEMBERS = ['static','ARIMA','ETS','xLSTM']
METHODS = MEMBERS + ['HubMean','CDCMedian','dynamic']


def controls():
    rows = []
    for f in folds(panel_data()):
        for c,y in zip(f.issue_regions, weekly_training(f), strict=True):
            preds = baselines(y)
            for h in (7,14):
                rows.append(dict(split=CALENDAR[f.origin],origin=str(f.origin.date()),code=c,
                                 horizon=h,**{k:v[1:1+h//7].sum() for k,v in preds.items()}))
        print(f.origin,flush=True)
    pd.DataFrame(rows).to_csv(DEST/'controls.csv',index=False)


def compare():
    df = pd.read_csv(DEST/'controls.csv')
    for model in ('static','dynamic'):
        data = pd.read_csv(pilot/model/'scores.csv')
        assert data.healthy.all() and data.truth_status.eq('scored').all()
        data = data.rename(columns={'median':model,'observed_total':'truth'})
        keys = KEY if model=='static' else KEY+['truth','cutoff']
        df = df.merge(data[KEY+['truth','cutoff',model]],on=keys,how='outer',
                      validate='one_to_one',indicator=True)
        assert df._merge.eq('both').all()
        df = df.drop(columns='_merge')
    df['HubMean'] = df[MEMBERS].mean(axis=1)
    df['CDCMedian'] = df[MEMBERS].median(axis=1)
    assert np.isfinite(df[METHODS+['truth']]).all().all()
    assert df.groupby(['split','horizon']).size().tolist()==[55,55,48,48]
    df.to_csv(DEST/'predictions.csv',index=False)
    long = df.melt(id_vars=KEY+['truth'],value_vars=METHODS,var_name='model')
    err = long.value-long.truth
    groups = ['split','horizon','model']
    countries = long.assign(ae=err.abs(),se=err**2).groupby(groups+['code']).agg(
        n=('ae','size'),mae=('ae','mean'),mse=('se','mean')).reset_index()
    countries['rmse'] = np.sqrt(countries.mse)
    countries.to_csv(DEST/'country.csv',index=False)
    summary = countries.groupby(groups).agg(n=('n','sum'),countries=('code','size'),
                                             mae=('mae','mean'),mse=('mse','mean')).reset_index()
    assert summary.countries.eq(5).all()
    summary['rmse'] = np.sqrt(summary.mse)
    summary.to_csv(DEST/'metrics.csv',index=False)
    print(summary.round(2).to_string(index=False))


if __name__ == '__main__':
    import sys
    if '--score-only' not in sys.argv:
        controls()
    if '--fit-only' not in sys.argv:
        compare()
