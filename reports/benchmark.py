"""From project root run python reports/benchmark.py."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
A = ROOT/'artifacts'
OUT = ROOT/'reports'/'comparison'
OUT.mkdir(exist_ok=True)
sys.path[:0] = [str(A/'xlstm'), str(ROOT/'src')]
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
import pandas as pd
import torch
from torch import nn
from xlstm import xLSTMBlockStack, xLSTMBlockStackConfig, mLSTMBlockConfig
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from epiwarn.pilot import panel_data
pilot = A/"pilot_2021_2022"  # Historical daily experiment only
torch.set_num_threads(2)


def baselines(y):
    z = np.log1p(np.asarray(y, float))
    assert np.isfinite(z).all()
    ar = ARIMA(z, order=(1,1,0)).fit()
    ets = ExponentialSmoothing(z,trend='add',damped_trend=True).fit()
    torch.manual_seed(42)
    cfg = xLSTMBlockStackConfig(mlstm_block=mLSTMBlockConfig(),context_length=8,
                                embedding_dim=16,num_blocks=1)
    model = nn.Sequential(nn.Linear(1,16),xLSTMBlockStack(cfg),nn.Linear(16,3))
    opt = torch.optim.AdamW(model.parameters(),lr=.005)
    series = torch.tensor(z,dtype=torch.float32)
    w = series.unfold(0,11,1)
    def predict(x):
        return x[:,-1:] + model((x-x[:,-1:]).unsqueeze(-1))[:,-1]
    for _ in range(40):
        opt.zero_grad()
        loss = (predict(w[:,:8])-w[:,8:]).abs().mean()
        loss.backward()
        opt.step()
    with torch.no_grad():
        pred = predict(series[-8:][None])[0].numpy()
    return {k:np.maximum(0,np.expm1(v)) for k,v in
            [('ARIMA',ar.forecast(3)),('ETS',ets.forecast(3)),('xLSTM',pred)]}


def local():
    panel = panel_data()
    data = pd.read_csv(pilot/'matched.csv')
    test = data[data.split.eq('test')]
    out = []
    for (c,t),g in test.groupby(['code','origin']):
        cutoff = pd.Timestamp(g.cutoff.iloc[0])
        s = panel[panel.code.eq(c)].set_index('date').loc[:cutoff]
        y = s.new_cases.where(s.valid_count).asfreq('D').to_numpy(float)
        weeks = y[-(len(y)//7)*7:].reshape(-1,7).sum(1)
        weeks = weeks[np.where(~np.isfinite(weeks))[0].max(initial=-1)+1:]
        vals = baselines(weeks)
        for h,d in g.groupby('horizon'):
            predictions = dict(zip(d.model,d['median']))
            predictions.update({k:v[1:1+h//7].sum() for k,v in vals.items()})
            out.append(dict(code=c,origin=t,horizon=h,truth=d.observed_total.iloc[0],**predictions))
        print(c,t,flush=True)
    pd.DataFrame(out).to_csv(OUT/'pilot.csv',index=False)


if __name__=='__main__':
    local()
