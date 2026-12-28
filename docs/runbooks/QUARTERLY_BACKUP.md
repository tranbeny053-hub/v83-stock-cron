# Sao lưu UCPE mỗi quý

Mỗi ba tháng, làm các bước này cùng lúc với lần gia hạn hằng tháng. Dùng máy Mac có
PostgreSQL 17 (từ 17.6), còn trống ít nhất 2 GB. Mở Terminal, gõ `cd`, thêm một dấu cách,
kéo thư mục mã UCPE từ Finder vào Terminal rồi nhấn Return.

## 1. Tạo tệp trên máy Mac

Trong Supabase, chọn đúng dự án UCPE, mở **Connect** và chọn **Session pooler** (cổng
5432). Bỏ dấu hai chấm và phần mật khẩu ngay trước dấu @ trong đường dẫn.

```sh
.venv/bin/python -m scripts.quarterly_backup make
```

Mật khẩu cơ sở dữ liệu là mật khẩu của tài khoản `postgres`, trong trình quản lý mật khẩu
của bạn. Nếu không còn, dừng lại và báo Claude. Đừng bấm **Reset password**: khóa chủ cơ sở
dữ liệu ở GitHub đang dùng mật khẩu đó.

Dán đường dẫn khi được hỏi, rồi nhập mật khẩu cơ sở dữ liệu. Terminal sẽ ẩn nội dung
bạn nhập. Tạo mật khẩu riêng cho bản sao lưu, dùng ít nhất 12 chữ, số hoặc dấu trên
bàn phím tiếng Anh. Nhập hai lần. Lưu trong trình quản lý mật khẩu, kèm ngày sao lưu.
**Mất mật khẩu thì không ai mở được tệp.** Giữ mật khẩu của từng bản còn lưu.

Chờ đến khi thấy đường dẫn tệp và dung lượng. Nếu có lệnh `hdiutil detach` trên màn
hình, chạy đúng lệnh đó để đóng ổ đĩa. Nếu báo lỗi, giữ các bản cũ và nhờ Claude kiểm tra.

Dòng `KHÔNG có trong bản sao: ucpe_lattice` nghĩa là tài khoản của bạn không được đọc phần
dữ liệu chạy thử tháng 11-12/2026. Các bảng chính vẫn đủ. Báo Claude biết một lần là được.

## 2. Chép lên Google Drive

Trong Finder, mở thư mục `UCPE-sao-luu` trong thư mục cá nhân. Tại
[Google Drive](https://drive.google.com), mở thư mục riêng, chọn **Mới → Tải tệp lên**
và chọn tệp `.sparseimage` vừa tạo. Chờ tải xong. Mở **Thông tin tệp → Chi tiết**,
so dung lượng với số byte Terminal đã báo. Nếu Drive làm tròn, tải tệp về và dùng
**Lấy thông tin** trong Finder để so số byte. Nếu khác nhau, tải lên lại.

## 3. Phục hồi thử

Bắt buộc với bản đầu tiên. Các quý sau nên làm lại, nhưng không bắt buộc.
Lần đầu, tải bản trên Drive về máy và thử chính tệp vừa tải. Có thể ngắt mạng.
Gõ lệnh sau, thêm một dấu cách, kéo tệp từ Finder vào Terminal rồi nhấn Return.

```sh
.venv/bin/python -m scripts.quarterly_backup rehearse
```

Nhập mật khẩu sao lưu. Chỉ khi mọi bảng đều khớp và dòng cuối là **PHỤC HỒI THỬ: ĐẠT**
mới coi là xong. Nếu không đạt, giữ các bản cũ và nhờ Claude kiểm tra. Sau khi thử đạt,
giữ bốn bản mới nhất trên cả máy Mac và Drive. Xóa bản tải về dùng để thử nếu bị trùng.

**ĐẠT** nghĩa là mọi bảng mở lại được, đủ dòng và đúng nội dung. Nó không kiểm tra quyền truy
cập; quyền nằm trong các tệp migration ở GitHub.

## Quy tắc khi phục hồi

Chỉ phục hồi thật khi mất cơ sở dữ liệu. Claude chuẩn bị việc phục hồi. Bản phục hồi
không được gửi cảnh báo, lặp lại thao tác đã dùng hoặc chạy lại nghiên cứu. Theo
`STATE.md`, thao tác đã dùng vẫn là đã dùng. Không ai mở các dòng dữ liệu để xem xác
suất. Xem một lần cũng tính là một lần xem.

Bản sao không chứa thông tin bí mật, mật khẩu, Space hay mã nguồn. Mã nguồn ở GitHub.
