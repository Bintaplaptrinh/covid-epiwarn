"""Refresh descriptive tables and figures from the verified SEA experiment."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent/'src'))
from epiwarn.pilot import panel_data,folds,OUT,CALENDAR
out=base/'comparison/sea'
file=base/'dynamic_draft.md'
doc=file.read_text(encoding='utf8')
def section(tag,anchor,body):
    global doc
    start,end=f'<!-- {tag} -->',f'<!-- /{tag} -->'
    if start in doc:
        doc=doc[:doc.index(start)]+doc[doc.index(end)+len(end):].lstrip()
    block=start+'\n'+body.strip()+'\n'+end+'\n\n'
    doc=doc.replace(anchor,block+anchor,1) if anchor else doc.rstrip()+'\n\n'+block
def table(header,rows):
    return '\n'.join('| '+' | '.join(map(str,r))+' |' for r in [header,['---']+['---:']*(len(header)-1),*rows])
def fmt(v,n=0):
    return f'{v:,.{n}f}'.translate(str.maketrans(',.','.,'))
def date(t):
    return t.strftime('%d/%m/%Y')
panel=panel_data()
assert len(panel)==3650 and panel.valid_count.all() and not panel.duplicated(['code','date']).any()
df=pd.read_csv(out/'predictions.csv',parse_dates=['origin','cutoff'])
test=df[df.split=='test']
rows=[]
for c,g in panel.groupby('code'):
    v=g.set_index('date').new_cases
    assert v.index.equals(pd.date_range('2021-01-01','2022-12-31'))
    rows.append([c,fmt(v.loc['2021'].sum()),fmt(v.loc['2022'].sum()),fmt(v.mean(),1),fmt(v.std(),1),fmt(v.median(),1),fmt(v.max()),date(v.idxmax()),int((v==0).sum())])
stats=table(['Nước','Tổng 2021','Tổng 2022','TB/ngày','ĐLC ngày','Trung vị','Đỉnh ngày','Ngày đỉnh','Ngày 0 ca'],rows)
schedule=[]
for f in folds(panel):
    t=f.origin
    g=df[df.origin==t]
    assert set(g.code)==set(f.issue_regions) and len(g)==2*len(f.issue_regions)
    assert g.cutoff.eq(f.cutoff).all()
    for r in g.itertuples():
        counts=panel.loc[(panel.code==r.code)&panel.date.between(t+pd.Timedelta(days=1),t+pd.Timedelta(days=r.horizon)),'new_cases']
        assert len(counts)==r.horizon and counts.sum()==r.truth
    a=f.training[f.training.code.isin(f.issue_regions)]
    assert a.date.min()==pd.Timestamp('2021-03-01') and a.date.max()==f.cutoff
    n=a.groupby('code').size()
    assert n.nunique()==1
    schedule.append([CALENDAR[t],date(t),date(f.cutoff),n.iloc[0]//7,len(f.issue_regions),*[date(t+pd.Timedelta(days=h)) for h in [1,7,14]]])
calendar=table(['Tập','Phát hành','Chốt dữ liệu','Tuần/nước','Nước','Bắt đầu','Hết 7 ngày','Hết 14 ngày'],schedule)
pd.DataFrame(schedule,columns=['split','origin','cutoff','train_weeks','countries','start','end7','end14']).to_csv(out/'calendar.csv',index=False)
fig,axes=plt.subplots(5,1,figsize=(11,8),sharex=True,layout='constrained')
for ax,(c,g) in zip(axes,panel.groupby('code')):
    v=g.set_index('date').new_cases.rolling(7).sum()
    ax.plot(v.index,v,color='#165469',lw=1.6)
    ax.axvspan(pd.Timestamp('2022-07-03'),pd.Timestamp('2022-09-11'),color='#e4a73b',alpha=.21)
    ax.axvspan(pd.Timestamp('2022-10-02'),pd.Timestamp('2022-12-11'),color='#249b77',alpha=.2)
    ax.set_ylabel(c,rotation=0,labelpad=22,weight='bold')
    ax.grid(axis='y',alpha=.2)
    ax.spines[['top','right']].set_visible(False)
    ax.yaxis.set_major_formatter(lambda x,pos:fmt(x))
axes[-1].xaxis.set_major_locator(mdates.MonthLocator(interval=3))
axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%m/%Y'))
fig.suptitle('Tổng số ca được báo cáo trong 7 ngày gần nhất',weight='bold')
fig.savefig(out/'series.png',dpi=170)
plt.close(fig)
section('data','Trong lịch sử từ 01/01/2021',r"""
### 2.1. Nguồn dữ liệu và đơn vị phân tích

Nghiên cứu hồi cứu sử dụng tệp `dataset/07dec20267/compact.csv` có cấu trúc tương tự Our World in Data. [Biên bản kiểm kê](../dataset/README.md) ghi nhận 635.097 dòng, 61 cột và 262 nhãn địa lý từ 01/01/2020 đến 08/11/2026, gồm cả vùng tổng hợp. Mã SHA-256 của bản lưu là `4be546959b228051ef8584eeecd3f913f22fa23a8e61d922ea920e906c876906`. Chưa xác minh được URL tải gốc, thời điểm thu thập và giấy phép. Cần hoàn thiện ba thông tin này trước khi công bố hoặc phân phối lại dữ liệu.

Đơn vị quan sát là một quốc gia trong một ngày lịch. Dùng `code` và `country` để nhận diện địa bàn, `date` để sắp thứ tự, `new_cases` làm số ca mới được báo cáo và `population` làm hệ số quy mô trong mô hình Poisson. Tại mỗi lần ước lượng, dùng dân số dương hợp lệ gần nhất trước hoặc đúng ngày chốt. Không đưa số tử vong, xét nghiệm hay tiêm chủng vào mô hình.

Mẫu theo phạm vi pilot gồm Việt Nam (VNM), Indonesia (IDN), Malaysia (MYS), Philippines (PHL) và Thái Lan (THA). Mỗi nước có đủ 730 ngày từ 01/01/2021 đến 31/12/2022. Trong 3.650 dòng, không có khóa nước–ngày trùng, ngày khuyết, giá trị thiếu, âm hoặc không nguyên ở biến đích. Các ngày báo cáo 0 ca được giữ nguyên. Năm nước này không đại diện cho toàn bộ Đông Nam Á.

### 2.2. Phân bố số ca ghi nhận

STATS

TB là trung bình, ĐLC là độ lệch chuẩn mẫu. Cột ngày 0 ca đếm số ngày có giá trị bằng 0 trong hai năm. Các thống kê toàn kỳ chỉ mô tả dữ liệu. Mỗi dự báo được ước lượng riêng với dữ liệu có trước ngày chốt tương ứng.

![Tổng trượt bảy ngày của năm quốc gia](comparison/sea/series.png)

*Hình 1. Vùng vàng đánh dấu thời gian phát hành dự báo phát triển, vùng xanh lá là thời gian phát hành kiểm thử. Từng nước có thang tung riêng. Tổng trượt dùng để minh họa diễn biến, còn mô hình Dynamic dùng tuần lịch không chồng lấn.*

### 2.3. Động cơ thay đổi mô hình
""".replace('STATS',stats))
section('design','- **Static**',r"""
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
""")
section('calendar','',"""## Phụ lục B. Lịch đối sánh

Mỗi dòng là một lần ước lượng lại. Hai kỳ dự báo có cùng ngày bắt đầu. Số tuần chỉ tính cho các nước đủ điều kiện phát hành. [Tải bảng lịch](comparison/sea/calendar.csv).

"""+calendar)
section('metrics','## 4. Kết quả tại Đông Nam Á',r"""
### 3.4. Biến đích và thước đo

Đặt $S_{i,t,H}=\sum_{j=1}^{H}Y_{i,t+j}$ với $H\in\{7,14\}$, trong đó $Y$ ở đây là số ca theo ngày. Sai số $e_{i,t,H}=\widehat S_{i,t,H}-S_{i,t,H}$ dương biểu thị dự báo cao hơn thực tế. Gọi $T_i$ là tập mốc được chấm cho nước $i$, $n_i=|T_i|$. Hai chỉ số chính có đơn vị ca.

$$
\mathrm{MAE}_H=\frac{1}{5}\sum_i\frac{1}{n_i}\sum_{t\in T_i}|e_{i,t,H}|,\qquad
\mathrm{RMSE}_H=\sqrt{\frac{1}{5}\sum_i\frac{1}{n_i}\sum_{t\in T_i}e_{i,t,H}^2}.
$$

Cách tính này cho Thái Lan cùng trọng số với mỗi nước khác dù chỉ có bốn mốc. RMSE nhạy hơn với sai số lớn. Để đánh giá phân phối dự báo, tính tỷ lệ tổng thực tế nằm trong khoảng trung tâm 50%, 80%, 95%, độ rộng trung bình và điểm khoảng có trọng số (WIS). [Công thức WIS](../src/epiwarn/evaluate.py) phạt khoảng quá rộng và các quan sát nằm ngoài khoảng. Chuẩn hóa WIS theo 100.000 dân trước khi lấy trung bình từng nước. WIS càng thấp càng tốt.
""")
rows=[]
for m in ['static','dynamic']:
    g=pd.read_csv(OUT/m/'scores.csv')
    for h,d in g[g.split=='test'].groupby('horizon'):
        a=d.groupby('code')[['signed_error','coverage_50','coverage_80','coverage_95','width_95','wis_per_100k']].mean().mean()
        rows.append([m.title(),h,fmt(a.signed_error),*[fmt(100*a[k],1)+'%' for k in ('coverage_50','coverage_80','coverage_95')],fmt(a.width_95),fmt(a.wis_per_100k,2)])
intervals=table(['Mô hình','Ngày','Sai lệch TB','Phủ 50%','Phủ 80%','Phủ 95%','Rộng 95%','WIS/100.000'],rows)
print(intervals)
section('uncertainty','## 5. Từ dự báo đến cảnh báo',"""### 4.4. Sai lệch và độ bất định trên tập kiểm thử

"""+intervals+"""

Ở kỳ 14 ngày, khoảng 95% của Dynamic bao phủ 96,4% theo trọng số đều giữa các nước, với độ rộng trung bình 84.900 ca. Static có khoảng hẹp hơn nhiều nhưng không bao phủ quan sát nào ở kỳ này. WIS giảm từ 38,24 xuống 6,73 trên 100.000 dân, cho thấy Dynamic đạt cân bằng tốt hơn giữa độ rộng và độ phủ trong mẫu.

Sai lệch trung bình dùng trung vị dự báo trừ số thực tế. Sai lệch và độ rộng đo bằng ca. Chỉ hai mô hình Bayes đã lưu đủ phân vị cho phép so sánh này. Khoảng có độ phủ cao vẫn có thể quá rộng để hỗ trợ quyết định. Độ phủ gần mức danh nghĩa trên số mốc ít chưa chứng minh hiệu chỉnh tốt.

### 4.5. Độ nhạy theo quốc gia

Bảng dưới ghi MAE 14 ngày trên đúng các mốc chung. Mỗi cột có một giá trị thấp nhất được in đậm.

""")
country=pd.read_csv(out/'country.csv')
q=country.query("split=='test' and horizon==14").pivot(index='model',columns='code',values='mae')
tb=table(['Mô hình',*q.columns],[[m,*[('**'+fmt(v)+'**') if v==q[c].min() else fmt(v) for c,v in row.items()]] for m,row in q.iterrows()])
doc=doc.replace('<!-- /uncertainty -->',tb+'\n<!-- /uncertainty -->')
section('repro','## Phụ lục A.',r"""
### 6.1. Khả năng tái lập

Các tham số của Static và Dynamic được lấy mẫu bằng NUTS với target_accept 0,95. Seed huấn luyện bằng 42 cộng số ngày từ 01/01/2021 đến mốc phát hành. Seed mô phỏng cộng thêm 100.000. Kiểm tra R-hat dưới 1,01, ESS bulk và tail ít nhất 400, không có phân kỳ và các thống kê hữu hạn. [Mã so sánh](sea_benchmark.py) kiểm tra khóa ghép cặp và điều kiện chấm điểm. [Mã tổng hợp](detail_draft.py) tái tạo thống kê từ dữ liệu đã xác minh và so từng tổng ca quan sát với các ngày đích tương ứng.

Kết quả không tách riêng được đóng góp của việc gộp tuần với đóng góp của trạng thái động vì hai thay đổi đi cùng nhau khi so với Static. Phân tích tiếp theo cần đối chiếu với Static theo tuần, lặp lại nhiều seed cho xLSTM và kiểm định trên giai đoạn chưa dùng để chọn cấu hình.
""")
doc=doc.replace('Normal(0, 1,5²)',r'$\mathcal N(0,1.5^2)$')
file.write_text(doc,encoding='utf8')
