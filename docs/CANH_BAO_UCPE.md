# UCPE: khi có cảnh báo thì làm gì

Trang này dành cho chủ app. Khi không chắc, chỉ cần nói với Claude tên của cảnh báo.
"Báo Claude" nghĩa là nhắn vào phiên Claude của app, giống câu "Hãy nhắn session để kiểm tra" bên Radar.

## 1. Các cảnh báo

| Tên cảnh báo | Nghĩa là gì | Bạn làm gì |
|---|---|---|
| **UCPE: kết quả SAI** | Hai sàn vẫn chạy, nhưng app trả lời sai, hoặc bản đang chạy không phải bản đã ghi nhận | Báo Claude. Đừng dùng số trên app cho tới khi sửa xong |
| **UCPE: dữ liệu gần quá cỡ** | Danh sách coin của sàn sắp lớn quá mức app đọc được | Báo Claude. App vẫn dùng được |
| **UCPE: 2 ngày chưa kiểm tra được** | Không mở được app, Binance đang nghỉ, hoặc GitHub đã tắt lịch chạy | Làm việc số 1 ở mục 2. Nếu không thấy nút, chờ 1 ngày rồi báo Claude |
| **UCPE: ngừng chấm điểm** | 36 giờ chưa chấm điểm được lần nào, hoặc lần chấm điểm vừa rồi bị lỗi | Như trên |
| **UCPE: khóa ghi dữ liệu sắp hết hạn** | Còn 7 ngày hoặc ít hơn | Làm việc số 2 ở mục 2 |
| **UCPE: DIỄN TẬP, không phải lỗi thật** | Đang thử xem cảnh báo có tới bạn không | Không cần làm gì |

- Khi một cảnh báo còn đang đỏ, bạn nhận email nhắc mỗi ngày cho tới khi nó xanh lại.
- Mỗi thứ Hai có một email báo cáo từ healthchecks.io. **Nếu thứ Hai không thấy email đó, bộ cảnh báo đã hỏng:** báo Claude.
- Báo nhầm hơn một lần trong một tháng thì cảnh báo đó phải được chỉnh hoặc bỏ.
- **Cảnh báo không thấy được:** bài kiểm tra chỉ thử AVAX và PAXG ở khung 4H, bằng đúng mã đang chạy nhưng trên máy của GitHub. Nó không thấy lỗi ở coin hay khung khác, lỗi đăng nhập, lỗi lịch sử, lỗi phía Radar, lỗi cài đặt riêng của app, lỗi ở đường nối riêng từ app tới sàn, và việc app chỉ còn dùng được một sàn là Binance. Bạn sẽ thấy trong lần phân tích kế tiếp; thấy lạ thì báo Claude.
- **Lưu kết quả:** nếu thẻ ghi "CHƯA XÁC NHẬN ĐÃ LƯU", lần phân tích đó có thể không được giữ. Kết quả trên màn hình vẫn đúng. Bị hai lần liền thì báo Claude.

## 2. Ba việc bạn tự làm được

1. **Bật lại lịch chạy.** Mở GitHub, vào kho code của app, chọn tab **Actions**. Bấm vào từng tên ở cột trái. Chỗ nào hiện nút **Enable workflow** thì bấm. GitHub tự tắt lịch khi kho code không có thay đổi trong 60 ngày, nên ở quý không có bản mới, việc này có thể lặp lại khoảng hai tháng một lần.
2. **Gia hạn khóa ghi dữ liệu** (mỗi 30 ngày, khoảng 5 phút). Nói với Claude "gia hạn khóa" rồi làm theo thẻ ở mục 3.
3. **Khởi động lại app** khi trang không mở được quá 1 giờ. Mở trang Space trên Hugging Face, vào **Settings**, bấm **Restart this Space**, chờ 5 phút. Việc này không xóa dữ liệu đã lưu.

Đừng tự làm: xóa Space, xóa khóa trong Settings, quay lại bản cũ, chạy lệnh trong cơ sở dữ liệu. Những việc đó cần Claude chuẩn bị trước.

## 3. Thẻ gia hạn hằng tháng

1. Trên máy Mac, tạo khóa mới (khóa nằm trong bộ nhớ tạm, không hiện ra màn hình):
   ```bash
   cd /Users/kha/Documents/Kha-app/UCPE && .venv/bin/python -m scripts.writer_signing_key mint
   ```
2. Mở Space trên Hugging Face, vào **Settings → Variables and secrets**. Ở dòng `SUPABASE_WRITER_JWT`, bấm **Replace** rồi dán (⌘V). **Thay, không xóa.** App tự khởi động lại.
3. Xóa bộ nhớ tạm:
   ```bash
   pbcopy < /dev/null
   ```
4. Chạy dòng lệnh `gh variable set …` mà bước 1 đã in ra. Nó ghi ngày hết hạn mới để cảnh báo nhắc đúng lúc.
5. Mở trang **Usage** của tổ chức trên Supabase, nhìn hai số. UCPE và Radar dùng chung một tổ chức, nên xem **tổng của cả hai app**:
   - dung lượng cơ sở dữ liệu: từ **400 MB** trở lên thì báo Claude (mức miễn phí là 500 MB);
   - lưu lượng trong tháng (Egress): từ **4 GB** trở lên thì báo Claude (mức miễn phí là 5 GB).
   - Hôm đó đã xem hai số này cho Radar rồi thì dùng lại, không cần mở lần nữa.
6. Nói với Claude "đã gia hạn", kèm hai số ở bước 5 và ngày hết hạn. Đừng gửi khóa.

Mỗi quý một lần, cùng buổi này, làm thêm bản sao lưu theo [thẻ sao lưu](runbooks/QUARTERLY_BACKUP.md).

## 4. Các khóa đang có và chỗ thu hồi

Không bao giờ dán giá trị của khóa vào chat, GitHub hay một file trong kho code.

| Khóa | Dùng để làm gì | Nằm ở đâu | Thu hồi hoặc đổi ở đâu |
|---|---|---|---|
| Mã vào app | Bạn đăng nhập | Space: `APP_ACCESS_CODE_HASH` | Space → Settings, thay bằng mã mới do Claude hướng dẫn tạo |
| `SUPABASE_WRITER_JWT` | App lưu kết quả | Space | Tự hết hạn sau 30 ngày. Bị lộ: Supabase → Project Settings → JWT Keys, hỏi Claude trước |
| Hai file trong `~/ucpe-keys` | Ký khóa ở trên | Máy Mac và trình quản lý mật khẩu của bạn | Như trên |
| `SUPABASE_PUBLISHABLE_KEY` | Đi kèm khóa ghi | Space | Supabase → Project Settings → API Keys |
| `SUPABASE_DB_URL` ở Space | App đọc lịch sử | Space | Supabase → SQL Editor, theo `SPACE_DB_CUTOVER.md` |
| `UCPE_RESOLVER_DB_URL` | Chấm điểm | GitHub → Settings → Secrets and variables → Actions | Supabase → SQL Editor, theo `RESOLVER_CUTOVER.md` |
| `UCPE_LATTICE_DB_URL` | Đợt chạy thử NG4 đã xong | Space | Xóa khi đóng đợt chạy thử, theo `NG4_PILOT_W2.md` |
| `SUPABASE_DB_URL` ở GitHub | Chủ cơ sở dữ liệu: chỉ dùng cho việc một lần mà bạn duyệt | GitHub → Settings → Environments → `production-db-owner` | Supabase → Project Settings → Database, đổi mật khẩu. Hỏi Claude trước |
| `SESSION_SIGNING_KEY` | Ký phiên đăng nhập | Space | Space → Settings, thay bằng chuỗi mới do Claude hướng dẫn tạo; ai đang mở app phải đăng nhập lại |
| Mật khẩu của các bản sao lưu | Mở file sao lưu | Trình quản lý mật khẩu của bạn | Không đổi được cho file cũ: xóa file đó ở máy Mac và Drive, làm bản mới |
| `uor-radar-2026-10` | Cho Radar hỏi UCPE. **Hiện không ai dùng:** Radar không giữ khóa này (phiên Radar xem ngày 23/12/2026) | UCPE chỉ giữ dấu vân tay | Supabase → SQL Editor, theo `CREDENTIAL_ROTATION.md` |
| `HC_PING_KEY` | Gửi cảnh báo | GitHub → Secrets | healthchecks.io → Project Settings |
| Đăng nhập Hugging Face của máy Mac | Claude đưa bản mới lên app khi bạn cho phép | Chuỗi khóa của máy Mac | Hugging Face → Settings → Access Tokens |
| Đăng nhập GitHub của máy Mac | Claude gộp code khi bạn cho phép | Chuỗi khóa của máy Mac | GitHub → Settings → Applications |

## 5. Cài cảnh báo lần đầu (một lần, khoảng 10 phút)

Đã có tài khoản (ví dụ đã cài cho Radar) thì bỏ qua bước 1. Dùng chung **một dự án có sẵn** cho cả hai app, vì nơi nhận email chỉ thuộc về từng dự án. Các bước dưới đây chỉ đụng tới cảnh báo của UCPE.

1. Mở <https://healthchecks.io>, bấm **Sign Up**, dùng email của bạn. Gói miễn phí là đủ.
2. Vào **Account Settings → Email Reports**. Chọn báo cáo **hằng tuần** (weekly) và nhắc **hằng ngày** (daily) khi có cảnh báo đang đỏ.
3. Mở dự án có sẵn, vào trang **Settings** của dự án. Tạo hai khóa: khóa API loại **read-write** và **ping key**. Để trang này mở.
4. Trên máy Mac, chạy lệnh dưới, dán khóa API rồi bấm Enter (khóa không hiện ra màn hình). Lệnh này tạo năm cảnh báo rồi diễn tập một lần, mất khoảng 4 phút:
   ```bash
   cd /Users/kha/Documents/Kha-app/UCPE && .venv/bin/python -m scripts.alarm_setup
   ```
5. Kiểm tra hộp thư, cả mục Spam: phải có email tên "UCPE: DIỄN TẬP, không phải lỗi thật".
6. Ghi ngày hết hạn của khóa ghi dữ liệu: chạy dòng `gh variable set …` ở bước 4 của mục 3. **Làm bước này trước bước 7**, nếu không sẽ có báo nhầm.
7. Đưa ping key vào GitHub: chạy lệnh dưới, dán ping key rồi bấm Enter:
   ```bash
   gh secret set HC_PING_KEY --repo tranbeny053-hub/v83-stock-cron
   ```
8. Quay lại trang ở bước 3, **xóa khóa API read-write**. Từ đây không cần nó nữa. Giữ ping key.
9. Nói với Claude "đã cài cảnh báo". Đừng gửi khóa nào.
