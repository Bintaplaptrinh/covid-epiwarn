# Tái lập đối sánh EpiWarn

## Thí nghiệm chính tại Đông Nam Á

Dùng môi trường bên dưới và kho xLSTM đã ghim. Từ thư mục dự án chạy lần lượt:

1. `python reports/refit_static.py` để fit lại Static, sau đó `python -m epiwarn.pilot` để tạo các mốc Dynamic còn thiếu. Để fit lại toàn bộ, sử dụng thư mục đầu ra mới trong pilot.py.
2. Chạy notebook 02, 03, 04, 05. Kết quả lưu trong artifacts/pilot_weekly_2021_2022.
3. `python reports/sea_benchmark.py` để huấn luyện ba đối chứng và ghép hai ensemble. Dùng `--score-only` nếu đã có sea/controls.csv và các bảng scores của notebook.
4. `python reports/summarize_errors.py` cho các chỉ số xác suất bổ sung.

[Bảng chính](sea/metrics.csv) · [Từng nước](sea/country.csv) · [Dự báo ghép cặp](sea/predictions.csv). Tệp pilot.csv ở thư mục cha lưu đối chứng cũ dùng Dynamic ngày với 26 cặp, chỉ dùng để truy vết.

## Phụ lục Mỹ và thí nghiệm cũ

Có thể tính lại bảng từ các tệp CSV đi kèm bằng `python reports/score_benchmark.py`. Tệp pilot.csv ghi tổng ca theo kỳ. Trong covid.csv và rsv.csv, cột ensemble là trung vị được công bố cho đúng tuần đích. Xem [báo cáo](../dynamic_draft.md).

Để huấn luyện lại, dùng Python 3.14 với các phụ thuộc của dự án, PyTorch 2.10.0, statsmodels 0.14.6, PyMC 6.4.0, pandas 2.3.3, NumPy 2.4.1 và pyarrow. Chạy notebook 02–03 trước cho pilot. Từ thư mục dự án, khôi phục ba kho vào artifacts nếu chưa có. Cần Git LFS cho tệp ca mắc của Mỹ.

| Kho | Thư mục | Commit | Dữ liệu cần có |
|---|---|---|---|
| [NX-AI](https://github.com/NX-AI/xlstm) | xlstm | b6ef486effc85e8160604a499c004abbd225b824 | xlstm/ |
| [CDC](https://github.com/CDCgov/rsv-forecast-hub) | rsv | 427718cdec88441324c00c08f72a02294d263e2d | target-data/time-series.parquet và model-output/RSVHub-ensemble |
| [Reich Lab](https://github.com/reichlab/covid19-forecast-hub) | hub | 3a6997b6abdcfabe321dd059ebe32334095d49b5 | data-truth/truth-Incident Cases.csv và data-processed/COVIDhub-ensemble từ tháng 7 đến tháng 9/2021 |

```powershell
python reports/benchmark.py
python reports/hub_benchmark.py covid
python reports/hub_benchmark.py rsv
python reports/score_benchmark.py
```

Thư mục data-processed/EpiWarn-Dynamic là bản xuất hồi cứu. Dùng mã US và hai tuần đích riêng, mỗi tuần có một dự báo điểm và bảy phân vị. Không dùng kết quả này để mô tả một lần nộp dự báo thời gian thực.
