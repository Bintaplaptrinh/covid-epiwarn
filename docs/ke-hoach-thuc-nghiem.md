# Đối chiếu đề tài và kế hoạch thực nghiệm EpiWarn

## 1. Mức độ hoàn thành đề giảng viên

**Pilot đã có đủ ba sản phẩm tối thiểu ở mục 5.** Chất lượng khoảng dự báo còn thấp. Lịch nghiên cứu mở rộng đã được triển khai trong mã, nhưng chưa có báo cáo huấn luyện đầy đủ trên 333 mốc. [Phiếu giao đề tài](../09_Canh_Bao_Dich_Benh.docx) · [Báo cáo pilot](../artifacts/baseline-verified/model-report.md)

| Mục trong đề | Đánh giá và bằng chứng |
|---|---|
| §3. Dữ liệu ngày theo vùng, 1–2 năm, ưu tiên có Việt Nam | Pilot dùng hai năm 2021–2022 cho năm nước, gồm Việt Nam. Snapshot có định dạng OWID; URL tải bản gốc và thời điểm thu thập vẫn chưa xác minh. [Kiểm kê dữ liệu](../dataset/README.md) |
| §4.1–4.3. Lý thuyết, tiền xử lý, mô hình phân cấp | Đã đặc tả likelihood, prior, posterior predictive và utility. Mã và pilot đã dùng Poisson phân cấp, dân số, tỷ lệ ca trễ theo vùng và khoảng trễ báo cáo giả định 7 ngày. Snapshot một phiên bản chỉ cho phép đánh giá hồi cứu. [Đặc tả và công thức](baseline.md) |
| §4.4 và §5.2. Dự báo 7–14 ngày và notebook theo vùng | Có bảng theo nước, tổng 7/14 ngày và khoảng dự báo trong notebook đã chạy. Bốn nước có ít nhất năm mốc kiểm thử chấm được ở cả hai chân trời. [Notebook pilot](../artifacts/baseline-verified/regional_forecasts.ipynb) |
| §4.5 và §5.1. Quyết định và báo cáo | Có báo cáo mô hình và lựa chọn theo lợi ích kỳ vọng cho ba mức can thiệp. Hiệu quả và chi phí là giả định kịch bản. [Báo cáo](../artifacts/baseline-verified/model-report.md) |
| §5.3. Độ nhạy với chi phí | Bảng quyết định có 618 dòng cho mỗi hệ số chi phí 0,5×, 1× và 2×; có hình thể hiện độ nhạy. [Bảng utility](../artifacts/baseline-verified/decisions.csv) · [Hình độ nhạy](../artifacts/baseline-verified/sensitivity.png) |

Pilot đạt kiểm tra lấy mẫu, nhưng khoảng danh nghĩa 80% chỉ bao phủ 1,8% ở 7 ngày và 0,0% ở 14 ngày theo trung bình các nước. Dự báo tiên nghiệm cũng có đuôi rất lớn. Đây là lý do ưu tiên kiểm tra độ phân tán, sai lệch trung tâm và prior trước khi tăng độ phức tạp. Các con số trên chỉ thuộc pilot; phiếu không đặt ngưỡng MAE hoặc coverage bắt buộc. Tương quan không gian và tham số biến thiên theo thời gian là phần đề xuất của giảng viên.

## 2. Hợp đồng đánh giá chung

Mỗi số 1–6 là một thí nghiệm riêng với giả thuyết, đối chứng và bảng kết quả riêng. TN6 có hai lượt kế tiếp. Các mô hình trong cùng một số là các nhánh so sánh. Đầu tiên chạy và lưu baseline trên toàn snapshot 239 chuỗi quốc gia/vùng lãnh thổ, 26 mốc phát triển và 307 mốc đánh giá theo lịch của phiên bản hiện tại. Giữ pilot để đối chiếu lịch sử. [Lịch và điều kiện đủ dữ liệu](baseline.md)

- Với ngày phát hành t, chỉ dùng lịch sử đến t−7. Chấm tổng ca báo cáo từ t+1 đến t+7 và t+14 trên cùng khóa nước, mốc, chân trời, phiên bản nhãn. Lưu cả các lần từ chối và mẫu số dự kiến. Tách báo cáo dồn theo tuần, thiếu dữ liệu và số 0 quan sát được.
- Chọn cấu hình trên các mốc phát triển theo thời gian. Chỉ cho phép nhãn huấn luyện, hiệu chỉnh khoảng hoặc trọng số controller đã đủ 14 ngày quan sát và đã qua độ trễ. Khóa cấu hình, seed, phiên bản mã và ngân sách trước khi mở kết quả đánh giá. Các mốc đã xem dùng để so sánh hồi cứu; nếu tái thiết kế từ các kết quả này, cần mốc mới chưa xem để xác nhận.
- Chỉ số chính là WIS trên 100.000 dân, trung bình theo nước rồi theo hai chân trời. Báo thêm MAE của trung vị, độ lệch có dấu, độ phủ và độ rộng khoảng 50/80/95%, tỷ lệ phát hành và chấm được. Xem riêng lúc bắt đầu tăng, giảm và tăng trở lại. Định lượng bất định của chênh lệch bằng lấy mẫu lại theo khối mốc liên tiếp, giữ các nước và hai mô hình trong cùng khối vì cửa sổ 14 ngày chồng lấn.
- Mỗi nhánh xuất bảng ghép cặp với baseline, chẩn đoán hội tụ hoặc độ ổn định qua seed, tài nguyên và quyết định ở ba kịch bản chi phí. Dùng tiêu chí cải thiện và độ phủ đã đăng ký trong [WISE](wise.md) cho quyết định thay thế. Nhánh thiếu dữ liệu đầu vào hoặc thiếu bằng chứng được ghi rõ. Đánh giá utility theo giả định; dữ liệu quan sát không cho biết số ca thực sự tránh được.

## TN1 · Độ phân tán của phân phối đếm

**Ưu tiên cao, khả thi ngay.** So sánh Poisson, NB2 và Generalized Poisson với cùng công thức trung bình, hiệu ứng quốc gia, offset dân số và đường mô phỏng. NB2 cho phép phương sai bằng μ + αμ². Với Generalized Poisson, ghi rõ dạng tham số hóa, miền hợp lệ, ánh xạ sang trung bình μ và kiểm tra chuẩn hóa/xác suất âm trước khi fit. Hiệu chỉnh prior qua mô phỏng trên dữ liệu phát triển.

**Quyết định.** So sánh phương sai theo mức trung bình, số 0, đuôi, bias và coverage. Nếu tăng độ phân tán chỉ làm rộng khoảng trong khi trung tâm vẫn lệch, giữ kết luận riêng cho hai vấn đề. Lưu likelihood tốt nhất trên phát triển làm ứng viên cho TN6.

## TN2 · ZIP, ZINB và hurdle

**Ưu tiên cao nếu TN1 còn dự báo thiếu số 0 trong thời kỳ báo cáo đều.** Đối chứng Poisson/NB2; so ZIP, ZINB, hurdle-Poisson và hurdle-NB với cùng đặc trưng. ZIP/ZINB trộn trạng thái luôn bằng 0 với phân phối đếm vốn cũng sinh được 0. Hurdle dự báo xác suất có ca trước, sau đó dự báo số ca dương bằng phân phối cắt tại 0. Chỉ dùng đặc trưng nhịp báo cáo biết trước cutoff. Giữ quy tắc từ chối với chuỗi mất báo cáo.

**Quyết định.** Ngoài WIS, chấm Brier cho biến có ca, độ hiệu chỉnh xác suất 0, sai số trên ngày dương và độ dài chuỗi 0. Kiểm tra độ nhạy prior vì xác suất thành phần 0 và độ phân tán có thể khó phân biệt. Trạng thái ẩn này không xác nhận một nước đã hết dịch.

## TN3 · DeepAR và Neural Hawkes

**DeepAR khả thi; Neural Hawkes phụ thuộc độ phân giải dữ liệu.** Huấn luyện mạng hồi tiếp chung cho các nước, giữ offset dân số và likelihood đếm đã chọn. Khi đánh giá, lấy mẫu đệ quy qua cả khoảng trễ; báo sai lệch theo bước để tách sai số trung tâm khỏi lan truyền sai số. Đối chứng là cùng likelihood với hàm trung bình của baseline.

Neural Hawkes mô tả cường độ sự kiện liên tục; CSV chỉ có tổng đếm theo ngày. Với snapshot hiện tại, nhánh khả thi là mô hình tự kích thích rời rạc với lịch sử đếm theo ngày, ghi rõ đây là biến thể. Neural Hawkes liên tục chỉ triển khai khi có thời điểm sự kiện phù hợp hoặc likelihood tích phân cho dữ liệu gộp đã được kiểm chứng trên mô phỏng. Không tự rải các ca trong ngày để tạo thời điểm nhiễm. Đánh giá thêm trên báo cáo dồn để phát hiện mô hình học lịch công bố.

## TN4 · Phân cấp thời gian và quá trình điểm không–thời gian

**Ưu tiên mô hình đếm phân cấp.** Thêm xu hướng tuần động, hiệu ứng quốc gia co về xu hướng chung, rồi so với cùng likelihood chỉ có intercept quốc gia. Mô phỏng hiệu ứng tuần tương lai trong từng đường dự báo. Kiểm tra sai lệch tại điểm đổi chiều và độ ổn định của phương sai bước thời gian.

Với dữ liệu quốc gia/ngày, có thể so nhánh thêm hiệu ứng láng giềng sau khi đăng ký nguồn bản đồ và ma trận kề, kiểm tra mã vùng, nước đảo và dữ liệu thiếu. Đây là mô hình đếm theo vùng. Để đánh giá quá trình điểm không–thời gian thực sự, cần vị trí/thời điểm sự kiện hoặc likelihood tích phân trên vùng và khoảng thời gian cùng giả định nhận dạng rõ ràng. Bỏ riêng thành phần không gian rồi đo chênh lệch ghép cặp; ưu tiên thấp cho nhánh điểm với dữ liệu hiện có.

## TN5 · Spline, KAN và hiệu chỉnh conformal

**Spline là đối chứng ít phức tạp.** Với likelihood cố định, so hàm tuyến tính, spline có phạt độ cong và KAN nhỏ cho log-tỷ lệ ca; dùng cùng đặc trưng lịch sử và mức phơi nhiễm dân số. Chọn số nút, độ phạt và kích thước mạng trên phát triển. Kiểm tra dự báo khi đầu vào ở ngoài khoảng thường gặp.

Chạy mỗi bộ dự báo trước và sau hiệu chỉnh conformal theo thời gian. Hiệu chỉnh riêng **tổng** 7 và 14 ngày bằng sai số của các dự báo quá khứ đã trưởng thành. Đây là lớp hiệu chỉnh khoảng; so cặp trước/sau cùng dự báo trung tâm để tách lợi ích của hiệu chỉnh khỏi thay đổi MAE. Báo coverage cùng độ rộng theo nước và theo pha; phụ thuộc thời gian và đổi nhịp báo cáo làm giới hạn bảo đảm độ phủ tiêu chuẩn.

## TN6 · xLSTM đơn và controller nhiều xLSTM

**6.1 — Một xLSTM dự báo cường độ.** Chọn phân phối đếm tốt nhất trong nhóm Poisson và các mở rộng ở TN1–2 trên tập phát triển; nếu lựa chọn là mixture/hurdle, giữ riêng tham số xác suất 0. Khóa likelihood và chính sách độ phân tán, thay bộ tính trung bình của thành phần đếm bằng xLSTM với liên kết dương và offset dân số. So với công thức trung bình cũ và LSTM thường có ngân sách tương đương. Ghim commit của thư viện, kiểm tra đầu ra batch × thời gian × đặc trưng, thêm đầu ra tham số đếm và kiểm thử rằng sửa dữ liệu tương lai không đổi dự báo quá khứ. README minh họa khối mạng, dự án phải tự thực hiện likelihood, lấy mẫu và đánh giá. [xLSTM-pytorch](https://github.com/styalai/xLSTM-pytorch)

**6.2 — Controller với n chuyên gia.** Bắt đầu với n=2 cho hai diễn biến giảm và tăng lại; thử n=3 với pha nền nếu tập phát triển có đủ đợt. So bốn nhánh: xLSTM đơn, tổ hợp trọng số cố định, controller không nhãn pha và controller có nhãn pha. Chọn một chuyên gia cho toàn bộ mỗi đường mô phỏng theo trọng số tại mốc phát hành. Controller chỉ dùng lịch sử, nhịp báo cáo và sai số đã quan sát đến cutoff; học trọng số từ dự báo ngoài mẫu trong giai đoạn phát triển.

Định nghĩa trước quy tắc nhận diện đợt trên ca báo cáo theo đầu người và nhịp báo cáo. Ví dụ thử ngưỡng nền và số kỳ liên tiếp trên phát triển rồi khóa chúng. `<BAT_DAU_DOT>` chỉ xuất hiện khi đã có đủ tín hiệu tăng. `<KET_THUC_DOT>` chỉ xuất hiện khi đã quan sát đủ số kỳ trở về nền. Giữ riêng số 0, mất báo cáo, đợt chưa kết thúc và tín hiệu tăng rồi tắt. Nhãn xác định bằng nhìn lại chỉ dùng làm đích hoặc để phân tầng kết quả.

**Kiểm tra “mồi lửa”.** Phát lại các lần tăng thật và các cửa sổ yên trên cùng nước; chấm MAE/WIS sau tín hiệu, độ trễ cảnh báo, bỏ sót và báo động giả theo định nghĩa đợt đã khóa. Thử chèn 0/1/5 ca vào cùng lịch sử để đo độ nhạy; phép chèn giả lập không có nhãn tương lai phản thực tế để chấm MAE. Chỉ chọn controller nếu hơn cả tổ hợp cố định và xLSTM đơn theo tiêu chí ghép cặp, với chi phí cảnh báo sai chấp nhận được. Chi phí huấn luyện và số đợt độc lập đủ để học controller là hai ràng buộc chính.

## Thứ tự thực hiện đề xuất

Hoàn tất baseline toàn snapshot → chạy TN1 và TN2 → khóa likelihood cho các so sánh → chạy các nhánh khả thi của TN3, TN4 và TN5 → TN6.1 → TN6.2. Mỗi số có hồ sơ cấu hình, bảng kết quả, hạn chế dữ liệu và kết luận riêng. Một nhánh bị hoãn vì thiếu dữ liệu sự kiện không cản trở các thí nghiệm còn lại.
