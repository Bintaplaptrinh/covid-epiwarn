# EpiWarn-Dynamic · Dự báo COVID-19 và cảnh báo sớm tại năm nước Đông Nam Á

**Bản thảo nghiên cứu hồi cứu · 2021–2022**

## 1. Kết quả chính

EpiWarn-Dynamic theo tuần đạt **MAE 10.744 ca và RMSE 17.255 ca cho tổng 14 ngày**, thấp nhất trong bảy phương pháp. So với Static, MAE giảm 70,5% và RMSE giảm 57,1%. So với ARIMA, chênh lệch nhỏ hơn nhiều, khoảng 120 ca MAE và 446 ca RMSE. Ở kỳ 7 ngày, CDCMedian có MAE thấp nhất và ARIMA có RMSE thấp nhất.

Kết quả mới bao gồm đủ 11 mốc kiểm thử của Việt Nam và 11 mốc của Philippines. Mô hình cũ không qua kiểm tra ổn định ở cả 22 mốc này. Nhờ đó, cả năm nước có mặt trong bảng so sánh. Chúng tôi chọn Dynamic làm giải pháp chính cho dự báo 14 ngày và phân tích rủi ro. Chưa có bằng chứng về ưu thế thống kê trên một tập kiểm thử độc lập.

## 2. Vấn đề dữ liệu và thay đổi mô hình

<!-- data -->
### 2.1. Nguồn dữ liệu và đơn vị phân tích

Nghiên cứu hồi cứu sử dụng tệp `dataset/07dec20267/compact.csv` có cấu trúc tương tự Our World in Data. [Biên bản kiểm kê](../dataset/README.md) ghi nhận 635.097 dòng, 61 cột và 262 nhãn địa lý từ 01/01/2020 đến 08/11/2026, gồm cả vùng tổng hợp. Mã SHA-256 của bản lưu là `4be546959b228051ef8584eeecd3f913f22fa23a8e61d922ea920e906c876906`. Chưa xác minh được URL tải gốc, thời điểm thu thập và giấy phép. Cần hoàn thiện ba thông tin này trước khi công bố hoặc phân phối lại dữ liệu.

Đơn vị quan sát là một quốc gia trong một ngày lịch. Dùng `code` và `country` để nhận diện địa bàn, `date` để sắp thứ tự, `new_cases` làm số ca mới được báo cáo và `population` làm hệ số quy mô trong mô hình Poisson. Tại mỗi lần ước lượng, dùng dân số dương hợp lệ gần nhất trước hoặc đúng ngày chốt. Không đưa số tử vong, xét nghiệm hay tiêm chủng vào mô hình.

Mẫu theo phạm vi pilot gồm Việt Nam (VNM), Indonesia (IDN), Malaysia (MYS), Philippines (PHL) và Thái Lan (THA). Mỗi nước có đủ 730 ngày từ 01/01/2021 đến 31/12/2022. Trong 3.650 dòng, không có khóa nước–ngày trùng, ngày khuyết, giá trị thiếu, âm hoặc không nguyên ở biến đích. Các ngày báo cáo 0 ca được giữ nguyên. Năm nước này không đại diện cho toàn bộ Đông Nam Á.

### 2.2. Phân bố số ca ghi nhận

| Nước | Tổng 2021 | Tổng 2022 | TB/ngày | ĐLC ngày | Trung vị | Đỉnh ngày | Ngày đỉnh | Ngày 0 ca |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| IDN | 3.519.522 | 2.457.095 | 8.187,1 | 12.062,3 | 4.287,0 | 64.718 | 16/02/2022 | 1 |
| MYS | 2.647.601 | 2.268.078 | 6.733,8 | 7.131,3 | 3.732,0 | 33.406 | 05/03/2022 | 4 |
| PHL | 2.371.346 | 1.218.790 | 4.918,0 | 6.470,2 | 2.191,0 | 38.867 | 15/01/2022 | 36 |
| THA | 2.216.551 | 2.500.484 | 6.461,7 | 7.377,2 | 2.958,0 | 28.379 | 01/04/2022 | 78 |
| VNM | 1.729.801 | 9.793.887 | 15.785,9 | 47.144,2 | 1.702,0 | 454.212 | 12/03/2022 | 24 |

TB là trung bình, ĐLC là độ lệch chuẩn mẫu. Cột ngày 0 ca đếm số ngày có giá trị bằng 0 trong hai năm. Các thống kê toàn kỳ chỉ mô tả dữ liệu. Mỗi dự báo được ước lượng riêng với dữ liệu có trước ngày chốt tương ứng.

![Tổng trượt bảy ngày của năm quốc gia](comparison/sea/series.png)

*Hình 1. Vùng vàng đánh dấu thời gian phát hành dự báo phát triển, vùng xanh lá là thời gian phát hành kiểm thử. Từng nước có thang tung riêng. Tổng trượt dùng để minh họa diễn biến, còn mô hình Dynamic dùng tuần lịch không chồng lấn.*

### 2.3. Động cơ thay đổi mô hình
<!-- /data -->

Trong lịch sử từ 01/01/2021 đến 25/09/2022, Việt Nam có 18 ngày báo cáo 0 ca, Philippines có 21. Độ lệch chuẩn sai phân log(1 + số ca) lần lượt là 1,55 và 1,96 theo ngày. Khi cộng ca theo tuần lịch, hai giá trị còn khoảng 0,80 và 0,47. Đây là mô tả biến động quan sát được. Chỉ từ dữ liệu này chưa thể xác định từng ngày 0 là do cách báo cáo hay do dịch.

Mô hình cũ tích lũy nhiễu hàng ngày trên thang log qua tối đa 21 bước. Biến động lớn khiến một số quỹ đạo vượt một tỷ ca mỗi ngày. Bản mới giữ nguyên số 0, cộng các ngày hợp lệ từ thứ Hai đến Chủ nhật, rồi ước lượng trực tiếp trạng thái tuần. Không cắt đuôi, thay số 0 hay loại riêng các mẫu có sai số lớn.

Với $P_i$ là dân số và $Y_{iw}$ là tổng ca báo cáo của tuần $w$ tại nước $i$, [mô hình](../src/epiwarn/pilot.py) dùng

$$
b_{i1}\sim N(\alpha,\tau^2),\qquad b_{iw}\mid b_{i,w-1}\sim N(b_{i,w-1},\sigma_i^2),\qquad
Y_{iw}\sim\mathrm{Poisson}((P_i/10^5)\exp b_{iw}).
$$

Các nước đủ điều kiện phát hành chia sẻ phân phối khởi đầu. Prior của $\alpha$ là $\mathcal N(0,1.5^2)$, của $\tau$ là HalfNormal(1), của $\sigma_i$ là HalfNormal với thang $0,2\sqrt{7}$. Mỗi mẫu hậu nghiệm sinh ba tuần. Bỏ tuần nối tương ứng với độ trễ 7 ngày. Lấy trung vị tuần đích đầu tiên và trung vị tổng hai tuần trong từng quỹ đạo. Mô hình này không cung cấp phân bố từng ngày trong tuần.

Cả 22 lần fit Dynamic đều đạt kiểm tra lấy mẫu với bốn chuỗi, 1.500 bước làm ấm và 2.000 mẫu giữ lại mỗi chuỗi. R-hat tối đa 1,00361, ESS bulk tối thiểu 5.986, ESS tail tối thiểu 4.585, không có phân kỳ. Không mốc Dynamic nào bị loại vì quỹ đạo bất thường. Giá trị mô phỏng tuần lớn nhất vẫn tới 67,28 triệu ca. Vượt qua kiểm tra số học chưa bảo đảm đuôi phân phối đáng tin cậy. RMSE kiểm thử 14 ngày của trung bình dự báo vẫn là 21.925 ca.

## 3. Đối sánh đồng nhất

Dữ liệu ca báo cáo từ một phiên bản lưu, phạm vi 01/01/2021–31/12/2022. Cửa sổ huấn luyện mở rộng đến ngày phát hành trừ 7 ngày. Dùng 11 Chủ nhật phát triển từ 03/07 đến 11/09/2022 và 11 Chủ nhật kiểm thử từ 02/10 đến 11/12/2022. Không ghép tuần nối vào nhãn. [Lịch và điều kiện hợp lệ](../SPEC.md).

<!-- design -->
### 3.1. Từ lịch sử quan sát đến mẫu huấn luyện

Đối với dự báo phát hành Chủ nhật $t$, ngày chốt là $c=t-7$. Khi xét một ngày huấn luyện $s$, [mã tiền xử lý](../src/epiwarn/preprocess.py) yêu cầu số ca hợp lệ trong ngày đó và bảy ngày liền trước. Tám tuần hoàn chỉnh kết thúc trước $s$ phải có đủ 56 quan sát, trong đó ít nhất sáu tuần có từ bốn ngày ghi nhận ca dương. Quy tắc này giảm nguy cơ xem chuỗi báo cáo dồn tuần là chuỗi thay đổi dịch theo ngày.

Ngày 01/01/2021 bắt đầu lịch sử thô. Ngày 01/03/2021 mới là ngày đầu tiên đủ điều kiện làm biến đích huấn luyện. Mỗi nước cần tối thiểu 84 ngày phản hồi hợp lệ. Tại thời điểm phát hành, kiểm tra lại nhịp báo cáo đến $c$ và bảy ngày gần nhất. Static cần ít nhất hai nước đủ lịch sử để ước lượng phân cấp. Các nước không đủ điều kiện phát hành không được tính vào điểm của bất kỳ phương pháp nào.

### 3.2. Chia tập theo thời gian và ước lượng lại

| Giai đoạn | Ngày chốt đầu → cuối | Số ngày huấn luyện/nước phát hành | Số tuần | Khoảng ngày đích 14 ngày của toàn giai đoạn |
|---|---|---:|---:|---|
| Phát triển, 11 mốc | 26/06 → 04/09/2022 | 483–553 | 69–79 | 04/07–25/09/2022 |
| Kiểm thử, 11 mốc | 25/09 → 04/12/2022 | 574–644 | 82–92 | 03/10–25/12/2022 |

Các cửa sổ huấn luyện lồng nhau. Sau mỗi tuần, mô hình được ước lượng lại từ đầu với dữ liệu đã có đến ngày chốt mới. Không chia ngẫu nhiên hay xáo trộn thời gian. Hai Chủ nhật 18/09 và 25/09 không phát hành dự báo. Nhãn cuối cùng của tập phát triển kết thúc 25/09, trùng ngày chốt đầu tiên của tập kiểm thử. Khi đã qua độ trễ, các giá trị thực tế cũ có thể tham gia huấn luyện cho mốc sau. Sáu ngày cuối năm nằm ngoài kỳ chấm điểm.

**Ví dụ ngày 02/10/2022.** Năm nước có 574 ngày huấn luyện mỗi nước, tương ứng 82 tuần đến 25/09. Từ 26/09 đến 02/10 là tuần nối được mô phỏng. Mô hình dự báo tổng ca 03–09/10 và 03–16/10. Với xLSTM, 82 tuần tạo 72 cửa sổ huấn luyện độ dài 11 tuần, gồm tám tuần đầu vào và ba tuần đầu ra. Cửa sổ dự báo cuối lấy tám tuần gần nhất đến 25/09.

Dùng tập phát triển để khảo sát hành vi và tập kiểm thử để trình bày kết quả chính. Các vấn đề ổn định đã được phát hiện trên chính lịch kiểm thử này trước khi đổi mô hình. Vì vậy đây là đánh giá hồi cứu sau điều chỉnh. Mô phỏng độ trễ bảy ngày trên một phiên bản dữ liệu cũng không loại bỏ được ảnh hưởng của các lần chỉnh sửa số liệu về sau. [Phụ lục B](#phụ-lục-b-lịch-đối-sánh) liệt kê từng mốc.

### 3.3. Cấu hình bảy phương pháp
<!-- /design -->

- **Static** dùng Poisson phân cấp với biến trễ 7 ngày, tham số cố định trong mỗi mẫu, dự báo đệ quy theo ngày và lấy trung vị tổng. Static có thể dùng lịch sử hợp lệ của nước tạm ngừng phát hành để ước lượng tham số chung.
- **Dynamic** dùng trạng thái tuần như mục 2. Các đối chứng đơn dưới đây dùng cùng chuỗi tuần đủ điều kiện với Dynamic.
- ARIMA(1,1,0) và ETS với xu hướng cộng giảm dần, không mùa vụ, chạy trên log1p của tổng tuần. [xLSTM của NX-AI](https://github.com/NX-AI/xlstm) dùng một khối mLSTM, 16 chiều, 8 tuần đầu vào và dự báo trực tiếp 3 tuần. Mạng học chênh lệch log1p so với tuần gần nhất bằng L1, AdamW, tốc độ học 0,005, 40 bước toàn lô, seed 42. Ba mô hình chuyển ngược về số ca và chặn dưới ở 0. Đây là cấu hình thí nghiệm đơn, chưa tối ưu từng kiến trúc.
- **HubMean** lấy trung bình đều của bốn dự báo điểm Static, ARIMA, ETS và xLSTM theo ý tưởng trọng số đều giai đoạn đầu của [COVIDhub-ensemble](https://github.com/reichlab/covid19-forecast-hub/blob/3a6997b6abdcfabe321dd059ebe32334095d49b5/data-processed/COVIDhub-ensemble/metadata-COVIDhub-ensemble.txt).
- **CDCMedian** lấy trung vị của đúng bốn dự báo trên, tham khảo [quy tắc median của RSVHub](https://github.com/CDCgov/rsv-forecast-hub/blob/427718cdec88441324c00c08f72a02294d263e2d/model-metadata/RSVHub-ensemble.yaml). Hai ensemble là bản mô phỏng địa phương trên dự báo điểm. Các Hub chính thức có tập thành viên riêng và đều từng dùng trung vị phân vị. Dynamic được giữ ngoài cả hai tổ hợp.

Cả bảy phương pháp cùng dự báo trên 55 cặp quốc gia–mốc phát triển và 48 cặp kiểm thử mỗi kỳ. Bảy mốc cuối của Thái Lan không đạt điều kiện báo cáo theo ngày nên loại đồng thời cho tất cả. Mỗi phương pháp có 206 dự báo, tổng cộng 1.442 dự báo. Mỗi nước có trọng số 1/5. Tính MAE và MSE riêng từng nước, lấy trung bình giữa năm nước rồi khai căn MSE để thu RMSE. Các bảng dùng đơn vị ca, làm tròn đến số nguyên.

<!-- metrics -->
### 3.4. Biến đích và thước đo

Đặt $S_{i,t,H}=\sum_{j=1}^{H}Y_{i,t+j}$ với $H\in\{7,14\}$, trong đó $Y$ ở đây là số ca theo ngày. Sai số $e_{i,t,H}=\widehat S_{i,t,H}-S_{i,t,H}$ dương biểu thị dự báo cao hơn thực tế. Gọi $T_i$ là tập mốc được chấm cho nước $i$, $n_i=|T_i|$. Hai chỉ số chính có đơn vị ca.

$$
\mathrm{MAE}_H=\frac{1}{5}\sum_i\frac{1}{n_i}\sum_{t\in T_i}|e_{i,t,H}|,\qquad
\mathrm{RMSE}_H=\sqrt{\frac{1}{5}\sum_i\frac{1}{n_i}\sum_{t\in T_i}e_{i,t,H}^2}.
$$

Cách tính này cho Thái Lan cùng trọng số với mỗi nước khác dù chỉ có bốn mốc. RMSE nhạy hơn với sai số lớn. Để đánh giá phân phối dự báo, tính tỷ lệ tổng thực tế nằm trong khoảng trung tâm 50%, 80%, 95%, độ rộng trung bình và điểm khoảng có trọng số (WIS). [Công thức WIS](../src/epiwarn/evaluate.py) phạt khoảng quá rộng và các quan sát nằm ngoài khoảng. Chuẩn hóa WIS theo 100.000 dân trước khi lấy trung bình từng nước. WIS càng thấp càng tốt.
<!-- /metrics -->

## 4. Kết quả tại Đông Nam Á

### 4.1. Kiểm thử

| Phương pháp | MAE 7 ngày | RMSE 7 ngày | MAE 14 ngày | RMSE 14 ngày |
|---|---:|---:|---:|---:|
| Static | 15.416 | 17.134 | 36.465 | 40.259 |
| ARIMA | 4.350 | **6.968** | 10.864 | 17.702 |
| ETS | 4.898 | 8.047 | 12.339 | 21.027 |
| xLSTM | 4.967 | 10.211 | 12.877 | 26.654 |
| HubMean | 6.379 | 8.390 | 15.533 | 21.041 |
| CDCMedian | **4.294** | 7.000 | 10.906 | 18.089 |
| Dynamic | 4.472 | 7.305 | **10.744** | **17.255** |

Ở kỳ 14 ngày, Dynamic có MAE thấp hơn ARIMA chủ yếu nhờ Philippines, nơi chênh lệch đạt 1.580 ca. Tại Việt Nam, ARIMA có MAE thấp hơn Dynamic 215 ca. Nếu cho từng cặp quốc gia–mốc trọng số bằng nhau, MAE 14 ngày của Dynamic và ARIMA lần lượt là 11.979 và 12.170 ca. Hai cách tính đều giữ nguyên thứ tự của cặp mô hình này.

### 4.2. Dynamic theo quốc gia trên tập kiểm thử

| Quốc gia | Mốc | MAE 7 ngày | RMSE 7 ngày | MAE 14 ngày | RMSE 14 ngày |
|---|---:|---:|---:|---:|---:|
| Việt Nam | 11 | 1.764 | 3.041 | 4.397 | 6.696 |
| Philippines | 11 | 2.112 | 2.822 | 5.317 | 6.848 |
| Indonesia | 11 | 11.921 | 14.419 | 29.033 | 34.502 |
| Malaysia | 11 | 5.524 | 6.331 | 12.695 | 14.092 |
| Thái Lan | 4 | 1.039 | 1.284 | 2.279 | 2.833 |

### 4.3. Tập phát triển

| Phương pháp | MAE 7 ngày | RMSE 7 ngày | MAE 14 ngày | RMSE 14 ngày |
|---|---:|---:|---:|---:|
| Static | 36.764 | 127.943 | 77.050 | 233.405 |
| ARIMA | 342.842 | 2.438.142 | 970.376 | 6.973.390 |
| ETS | 467.104 | 3.357.747 | 2.652.397 | 19.440.751 |
| xLSTM | 40.908 | 207.565 | 91.261 | 457.070 |
| HubMean | 220.415 | 1.524.572 | 944.678 | 6.767.144 |
| CDCMedian | 191.748 | 1.317.226 | 530.448 | 3.709.776 |
| Dynamic | **25.070** | **106.518** | **52.894** | **189.427** |

Sai số phát triển chịu ảnh hưởng mạnh của Việt Nam tại mốc 14/08/2022. Tổng ca 14 ngày thực tế là 37.242, Dynamic dự báo 1.181.285 và ETS khoảng 144 triệu. Bảng giữ nguyên mốc này. Cần kiểm tra biến động báo cáo trước khi dùng các dự báo cực đoan để ra quyết định.

<!-- uncertainty -->
### 4.4. Sai lệch và độ bất định trên tập kiểm thử

| Mô hình | Ngày | Sai lệch TB | Phủ 50% | Phủ 80% | Phủ 95% | Rộng 95% | WIS/100.000 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Static | 7 | 15.202 | 1,8% | 1,8% | 1,8% | 1.176 | 16,11 |
| Static | 14 | 36.115 | 0,0% | 0,0% | 0,0% | 2.434 | 38,24 |
| Dynamic | 7 | 889 | 57,3% | 89,1% | 100,0% | 36.731 | 2,90 |
| Dynamic | 14 | 2.677 | 57,3% | 87,3% | 96,4% | 84.900 | 6,73 |

Ở kỳ 14 ngày, khoảng 95% của Dynamic bao phủ 96,4% theo trọng số đều giữa các nước, với độ rộng trung bình 84.900 ca. Static có khoảng hẹp hơn nhiều nhưng không bao phủ quan sát nào ở kỳ này. WIS giảm từ 38,24 xuống 6,73 trên 100.000 dân, cho thấy Dynamic đạt cân bằng tốt hơn giữa độ rộng và độ phủ trong mẫu.

Sai lệch trung bình dùng trung vị dự báo trừ số thực tế. Sai lệch và độ rộng đo bằng ca. Chỉ hai mô hình Bayes đã lưu đủ phân vị cho phép so sánh này. Khoảng có độ phủ cao vẫn có thể quá rộng để hỗ trợ quyết định. Độ phủ gần mức danh nghĩa trên số mốc ít chưa chứng minh hiệu chỉnh tốt.

### 4.5. Độ nhạy theo quốc gia

Bảng dưới ghi MAE 14 ngày trên đúng các mốc chung. Mỗi cột có một giá trị thấp nhất được in đậm.
| Mô hình | IDN | MYS | PHL | THA | VNM |
| --- | ---: | ---: | ---: | ---: | ---: |
| ARIMA | 28.613 | 12.721 | 6.898 | 1.905 | 4.181 |
| CDCMedian | **26.343** | 12.887 | 8.869 | 1.948 | 4.483 |
| ETS | 32.992 | 13.853 | 8.308 | 2.001 | 4.539 |
| HubMean | 27.854 | 12.748 | 12.521 | 8.968 | 15.574 |
| dynamic | 29.033 | 12.695 | **5.317** | 2.279 | 4.397 |
| static | 45.376 | 17.261 | 34.146 | 33.628 | 51.915 |
| xLSTM | 37.486 | **12.142** | 9.137 | **1.458** | **4.163** |
<!-- /uncertainty -->

## 5. Từ dự báo đến cảnh báo

[Notebook 04](../notebooks/04_bayesian_decision_threshold.ipynb) tính tỷ lệ quỹ đạo vượt phân vị 90% của tổng trượt lịch sử cùng kỳ đến cutoff. Theo [Parag và cộng sự, phương trình 1](https://doi.org/10.1038/s42005-025-02358-w), chi phí giả định báo giả 1, bỏ sót 4, quyết định đúng 0 cho ngưỡng cảnh báo 20%. Không có sự kiện vượt ngưỡng hoặc cảnh báo trong 48 cặp kiểm thử ở mỗi kỳ. Chưa đánh giá được khả năng phát hiện đợt bùng phát.

[Notebook 05](../notebooks/05_growth_probability.ipynb) tính xác suất tổng ca tuần hai lớn hơn 1,2 lần tuần một. RMSE xác suất so với nhãn nhị phân là 0,3937 cho Dynamic và 0,7301 cho Static. Đây là tăng trưởng ca báo cáo. Cần đánh giá thêm hiệu chỉnh xác suất trên nhiều giai đoạn dịch.

## 6. Kết luận và giới hạn

Dynamic theo tuần khôi phục toàn bộ các mốc hợp lệ ở hai nước từng bị loại và đạt sai số 14 ngày thấp nhất trong bảy cấu hình đã chạy. Một số mốc cách nhau bảy ngày có nhãn 14 ngày chồng lấn. Việc thay đổi mô hình sau khi xem tập kiểm thử cũ khiến kết quả mang tính hồi cứu. Chưa nên dùng điểm số này để khẳng định ưu thế trên các đợt dịch mới. Các thử nghiệm Mỹ trong phụ lục dùng phiên bản một chuỗi riêng và không tham gia xếp hạng chính.

[Tái lập](comparison/README.md) · [Bảng tổng hợp](comparison/sea/metrics.csv) · [Theo quốc gia](comparison/sea/country.csv) · [Dự báo và nhãn](comparison/sea/predictions.csv)

<!-- repro -->
### 6.1. Khả năng tái lập

Các tham số của Static và Dynamic được lấy mẫu bằng NUTS với target_accept 0,95. Seed huấn luyện bằng 42 cộng số ngày từ 01/01/2021 đến mốc phát hành. Seed mô phỏng cộng thêm 100.000. Kiểm tra R-hat dưới 1,01, ESS bulk và tail ít nhất 400, không có phân kỳ và các thống kê hữu hạn. [Mã so sánh](sea_benchmark.py) kiểm tra khóa ghép cặp và điều kiện chấm điểm. [Mã tổng hợp](detail_draft.py) tái tạo thống kê từ dữ liệu đã xác minh và so từng tổng ca quan sát với các ngày đích tương ứng.

Kết quả không tách riêng được đóng góp của việc gộp tuần với đóng góp của trạng thái động vì hai thay đổi đi cùng nhau khi so với Static. Phân tích tiếp theo cần đối chiếu với Static theo tuần, lặp lại nhiều seed cho xLSTM và kiểm định trên giai đoạn chưa dùng để chọn cấu hình.
<!-- /repro -->

## Phụ lục A. Đối sánh tại Mỹ


**Hai bài thử Mỹ.** Dùng 52 tuần hoàn chỉnh trước mỗi mốc, 4 chuỗi NUTS, 750 bước làm ấm và 1.000 mẫu giữ lại mỗi chuỗi. Dynamic theo tuần sử dụng một chuỗi quốc gia, mức log ban đầu N(0, 5²), độ lệch chuẩn bước đi có prior HalfNormal(0,2√7) và quan sát Poisson. Không có phân cấp giữa địa bàn trong phiên bản này. Cả 25 lần fit có R-hat lớn nhất dưới 1,01 và không có phân kỳ. Dự báo đối chứng công bố là phân vị 0,5 từ đúng tệp của từng Hub. Hai cột tuần là số phát sinh riêng từng tuần, khác với tổng tích lũy 14 ngày của pilot.


### A.1. COVID-19 tại Mỹ · Ca mới từng tuần

So sánh 12 thứ Hai từ 05/07 đến 20/09/2021 với [COVIDhub-ensemble](https://github.com/reichlab/covid19-forecast-hub/tree/master/data-processed/COVIDhub-ensemble). Ngày 27/09 thiếu dự báo tuần hai của ensemble nên loại cả mốc. Các mô hình chạy lại sử dụng số liệu đã chỉnh sửa đến thứ Bảy trước ngày phát hành. Ensemble được lập tại thời điểm thực, có thể sử dụng thông tin khác. Đây là đối sánh trên cùng nhãn đích, chưa tái lập hoàn toàn điều kiện thông tin lịch sử.

| Phương pháp | MAE tuần 1 | RMSE tuần 1 | MAE tuần 2 | RMSE tuần 2 |
|---|---:|---:|---:|---:|
| COVIDhub-ensemble | 81.149 | 93.833 | 143.138 | 163.325 |
| **Dynamic theo tuần** | 115.184 | 131.220 | 222.030 | 246.385 |
| ARIMA | 69.122 | 84.692 | **129.853** | **145.014** |
| ETS | **65.717** | **84.253** | 151.358 | 165.059 |
| xLSTM | 70.809 | 85.992 | 175.036 | 214.839 |

Dynamic đứng cuối bảng này. Bước đi ngẫu nhiên không có xu hướng rõ ràng nên có thể phản ứng chậm trong các đợt tăng nhanh. Cần kiểm định riêng giả thuyết này.

### A.2. RSV tại Mỹ · Lượt nhập viện xác nhận theo tuần

Đối chiếu [RSVHub-ensemble do CDC công bố](https://www.cdc.gov/cfa-modeling-and-forecasting/rsv-data-vis/index.html?tab=0) bằng [kho dự báo CDC](https://github.com/CDCgov/rsv-forecast-hub). Chọn 13 thứ Bảy từ 03/01 đến 28/03/2026, mã US, biến wk inc rsv hosp, horizon 1 và 2. Mô hình dùng bản dữ liệu mới nhất có đến thứ Tư trước mốc, chấm theo bản mới nhất có đến 31/05/2026. Bỏ tuần hiện tại có horizon 0. Không sử dụng tỷ lệ khám cấp cứu.

| Phương pháp | MAE tuần 1 | RMSE tuần 1 | MAE tuần 2 | RMSE tuần 2 |
|---|---:|---:|---:|---:|
| RSVHub-ensemble | 1.306 | 1.576 | 1.807 | 2.289 |
| **Dynamic theo tuần** | **1.249** | **1.564** | **1.671** | 1.966 |
| ARIMA | 1.464 | 1.608 | 1.722 | **1.931** |
| ETS | 1.335 | 1.587 | 1.905 | 2.139 |
| xLSTM | 1.285 | 1.579 | 2.133 | 2.540 |

Dynamic có sai số thấp hơn RSVHub-ensemble trên cả bốn chỉ số. Chênh lệch RMSE tuần một chỉ khoảng 11 lượt theo số chưa làm tròn. Mẫu nhỏ và mốc gần nhau hạn chế kết luận về độ ổn định. Chưa kiểm định ý nghĩa thống kê.

[US COVID-19 Forecast Hub](https://github.com/reichlab/covid19-forecast-hub) dừng nhận dự báo mới từ 01/05/2024. Bản tích hợp cục bộ gồm [12 tệp và metadata](comparison/data-processed/EpiWarn-Dynamic), mỗi mốc có dự báo điểm và bảy phân vị cho từng tuần đích. Đã kiểm tra thứ tự phân vị, ngày đích, địa bàn và trung vị. Không có lần nộp chính thức. Nguồn dữ liệu COVID-19 của Mỹ theo [Cramer và cộng sự, Scientific Data 2022](https://doi.org/10.1038/s41597-022-01517-w), dự báo COVIDhub-ensemble theo CC BY 4.0.

[Tái lập](comparison/README.md) · [Bảng điểm chưa làm tròn](comparison/metrics.csv) · [COVID-19 Mỹ](comparison/covid.csv) · [RSV Mỹ](comparison/rsv.csv)

<!-- calendar -->
## Phụ lục B. Lịch đối sánh

Mỗi dòng là một lần ước lượng lại. Hai kỳ dự báo có cùng ngày bắt đầu. Số tuần chỉ tính cho các nước đủ điều kiện phát hành. [Tải bảng lịch](comparison/sea/calendar.csv).

| Tập | Phát hành | Chốt dữ liệu | Tuần/nước | Nước | Bắt đầu | Hết 7 ngày | Hết 14 ngày |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| development | 03/07/2022 | 26/06/2022 | 69 | 5 | 04/07/2022 | 10/07/2022 | 17/07/2022 |
| development | 10/07/2022 | 03/07/2022 | 70 | 5 | 11/07/2022 | 17/07/2022 | 24/07/2022 |
| development | 17/07/2022 | 10/07/2022 | 71 | 5 | 18/07/2022 | 24/07/2022 | 31/07/2022 |
| development | 24/07/2022 | 17/07/2022 | 72 | 5 | 25/07/2022 | 31/07/2022 | 07/08/2022 |
| development | 31/07/2022 | 24/07/2022 | 73 | 5 | 01/08/2022 | 07/08/2022 | 14/08/2022 |
| development | 07/08/2022 | 31/07/2022 | 74 | 5 | 08/08/2022 | 14/08/2022 | 21/08/2022 |
| development | 14/08/2022 | 07/08/2022 | 75 | 5 | 15/08/2022 | 21/08/2022 | 28/08/2022 |
| development | 21/08/2022 | 14/08/2022 | 76 | 5 | 22/08/2022 | 28/08/2022 | 04/09/2022 |
| development | 28/08/2022 | 21/08/2022 | 77 | 5 | 29/08/2022 | 04/09/2022 | 11/09/2022 |
| development | 04/09/2022 | 28/08/2022 | 78 | 5 | 05/09/2022 | 11/09/2022 | 18/09/2022 |
| development | 11/09/2022 | 04/09/2022 | 79 | 5 | 12/09/2022 | 18/09/2022 | 25/09/2022 |
| test | 02/10/2022 | 25/09/2022 | 82 | 5 | 03/10/2022 | 09/10/2022 | 16/10/2022 |
| test | 09/10/2022 | 02/10/2022 | 83 | 5 | 10/10/2022 | 16/10/2022 | 23/10/2022 |
| test | 16/10/2022 | 09/10/2022 | 84 | 5 | 17/10/2022 | 23/10/2022 | 30/10/2022 |
| test | 23/10/2022 | 16/10/2022 | 85 | 5 | 24/10/2022 | 30/10/2022 | 06/11/2022 |
| test | 30/10/2022 | 23/10/2022 | 86 | 4 | 31/10/2022 | 06/11/2022 | 13/11/2022 |
| test | 06/11/2022 | 30/10/2022 | 87 | 4 | 07/11/2022 | 13/11/2022 | 20/11/2022 |
| test | 13/11/2022 | 06/11/2022 | 88 | 4 | 14/11/2022 | 20/11/2022 | 27/11/2022 |
| test | 20/11/2022 | 13/11/2022 | 89 | 4 | 21/11/2022 | 27/11/2022 | 04/12/2022 |
| test | 27/11/2022 | 20/11/2022 | 90 | 4 | 28/11/2022 | 04/12/2022 | 11/12/2022 |
| test | 04/12/2022 | 27/11/2022 | 91 | 4 | 05/12/2022 | 11/12/2022 | 18/12/2022 |
| test | 11/12/2022 | 04/12/2022 | 92 | 4 | 12/12/2022 | 18/12/2022 | 25/12/2022 |
<!-- /calendar -->

