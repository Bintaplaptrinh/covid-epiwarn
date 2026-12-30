"""Force a fresh fit of the daily Static reference before notebook 02."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from benchmark import ROOT
from epiwarn.pilot import panel_data, folds, save_static

if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        list(pool.map(partial(save_static, refit=True), folds(panel_data())))
