# Yến Sào Thiên Nga – Product Manager

## Tính năng
- Giữ giao diện website hiện tại, giỏ hàng, mục Công dụng và hai ảnh yến 100gr/50gr đã nhúng ở bản gốc.
- Trang quản trị tại `/admin`, đăng nhập bằng PIN.
- Thêm/sửa/xóa sản phẩm, tải ảnh lên, quản lý hương vị.
- Database SQLite được truy cập qua API; website công khai đọc dữ liệu từ API. Các trình duyệt tự tải lại danh sách mỗi 15 giây.

## Chạy trên Windows
1. Cài Python 3.10 trở lên trên máy chủ.
2. Giải nén toàn bộ thư mục vào máy tính sẽ làm máy chủ.
3. Mở `start_server.bat`. Lần đầu cần Internet để cài thư viện Python.
4. Trên máy chủ mở `http://localhost:8000`. Máy khác cùng mạng mở `http://IP-MAY-CHU:8000`.
5. Mở `http://IP-MAY-CHU:8000/admin` để quản trị.

## Bảo mật bắt buộc trước khi dùng thật
- PIN mặc định trong file chạy là `123456`. Đổi dòng `set THIENNGA_ADMIN_PIN=123456` trong `start_server.bat` thành PIN riêng trước khi chạy.
- Chỉ mở cổng 8000 trong mạng LAN tin cậy; không port-forward ra Internet. PIN được xác thực phía server, token quản trị hết hạn sau 8 giờ.
- Không đặt database trực tiếp trên thư mục SMB dùng chung. Hãy chạy server trên một PC và để database trên ổ cục bộ của PC đó. Sao lưu định kỳ thư mục `database` và `storage`.
- Bản này chưa có thanh toán trực tuyến, quản lý đơn hàng tập trung, HTTPS hoặc tài khoản nhiều quản trị viên.

## Dữ liệu
- `database/products.db`: dữ liệu thật, tự tạo khi chạy lần đầu.
- `database/seed_products.json`: 4 sản phẩm ban đầu.
- `storage/product_images`: ảnh sản phẩm, bao gồm ảnh 100gr và 50gr đã trích từ HTML cũ.

## V2 - Đơn hàng, Telegram, Zalo
- Đơn hàng được lưu vào SQLite; Admin xem tại /admin, cập nhật trạng thái, làm mới tự động mỗi 15 giây.
- Telegram: tạo bot bằng @BotFather; Phú và Loan mở bot và bấm Start. Dùng API getUpdates của bot để lấy chat.id của từng người (không chia sẻ token). Sao chép config.example.bat thành config.bat, đặt PIN riêng, token và hai chat ID phân cách bằng dấu phẩy. Khởi động lại server. Không đưa config.bat lên mạng hoặc chia sẻ ZIP chứa token.
- Telegram gửi sau khi lưu đơn; nếu chưa cấu hình hoặc gửi lỗi, Admin vẫn nhận đơn và có thể bấm Gửi lại Telegram. Không gửi lại cho chat đã ghi nhận thành công. Nếu máy chủ dừng đột ngột, kiểm tra đơn chờ gửi và gửi lại thủ công.
- Zalo: khách sao chép đơn rồi mở Zalo Phú hoặc Loan, tự dán và gửi. Không tự động gửi Zalo cá nhân. Cần xác nhận hai tài khoản cho phép liên hệ.
- Dữ liệu khách hàng được lưu trên máy chủ và chuyển qua Telegram nếu bật. Chỉ cấp quyền quản trị cho người có trách nhiệm. Sao lưu database/products.db khi máy chủ đã dừng. Đổi PIN mặc định; chỉ dùng LAN tin cậy, cần HTTPS, giới hạn truy cập và chống spam trước khi công khai Internet.

## Đổi mật khẩu Admin
Sau khi đăng nhập, mở Đổi mật khẩu, nhập mật khẩu hiện tại và mật khẩu mới (ít nhất 8 ký tự), xác nhận rồi lưu. Các phiên đăng nhập cũ bị thu hồi. Mật khẩu được lưu dưới dạng băm trong database/products.db; biến THIENNGA_ADMIN_PIN chỉ dùng khi khởi tạo thông tin đăng nhập lần đầu. Giữ lại cơ sở dữ liệu khi nâng cấp.


## V2.4
Admin: bật âm thanh bằng nút chuông sau khi đăng nhập; kiểm tra đơn mới mỗi 15 giây khi trang hoạt động (trình duyệt có thể trì hoãn). Số trên tab là mọi đơn chưa hoàn thành/chưa hủy. Xuất Excel toàn bộ đơn hàng. Doanh thu theo ngày, tuần, tháng, năm và tổng, theo ngày tạo đơn, chỉ đơn hoàn thành.
