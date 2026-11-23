# Kết quả test khách và admin — 22/11/2026

Môi trường: Chrome, `http://localhost:3000`, API local. Một cửa sổ khách chưa đăng nhập, một cửa sổ admin đã đăng nhập (Admin QA). Chỉ COD. Không checkout chuyển khoản, không mở `/don-hang/thanh-toan`, không gọi webhook SePay, không vào workspace HLV hay cộng tác viên.

Pass chỉ khi chữ, nút và trang sau click khớp expected. Response của chính request do trang gửi được dùng để ghi mã đơn và tiền. Pytest không được dùng làm bằng chứng Pass. Case không có chỗ bấm trên UI ghi Blocked. Case chuyển khoản ghi Ngoài phạm vi.

Phiên bấm trên Chrome của máy bị dừng khi modal “Xác nhận quản trị” đang chờ mật khẩu cho lần Lưu nội dung web. Các case chưa bấm tới sau thời điểm đó ghi Chưa bấm.

## Dữ liệu tạo trong lượt này

| Việc | Kết quả trên màn hình |
| --- | --- |
| Đơn COD 1 | `TAPTOT-5SIJ5`, id 51, 500.000 đ, `payment_status` COD. Đã đi Đóng gói → Đang giao → Hoàn thành, rồi bấm nhầm “Khách trả hàng”. Mã `TT-M82Q-WG5A` thành Đã hủy. |
| Đơn COD 2 | `TAPTOT-4ATTG`, id 52, người nhận Nguyen Van A, `0901234567`, 12 Le Loi, Phường Hoàn Kiếm, Thành phố Hà Nội. Hàng Dây kháng lực ngũ sắc × 1, 500.000 đ. Response 201: `awaiting_confirm`, `payment_method=cod`, `payment_status=cod`, promo null. Dropdown cho nhảy thẳng Hoàn thành. Mã `TT-ZKX5-QYEX` vẫn Chưa dùng. |
| Tồn dây kháng lực | Trước đơn 52: Còn 15. Sau khi đơn 52 thành Hoàn thành: Còn 14. |
| Dụng cụ admin | id 510, tên “QA band sua”, slug `qa-band-2211`, lọc “Đã ẩn”. Không xóa kit chuẩn. |
| Tư vấn | QA Khach UI / 0901234567, trạng thái Chốt, ghi chú “Da goi Zalo QA UI”. |
| Tài khoản mới | `qa.hlv2211@example.com` (QA HLV 2211), `qa.ctv2211@example.com` (QA CTV 2211, chưa tạo mã, 0 đơn). Không đăng nhập hai tài khoản này. |
| In bìa | `bia-TAPTOT-5SIJ5.pdf`, 390 KB, trong Downloads. |
| Nội dung web | Đã gõ thêm `QA2211` vào đoạn mở đầu Điều khoản, bấm Lưu, modal mật khẩu hiện ra và chưa được xác nhận. `GET /dieu-khoan` không chứa `QA2211`. |

Baseline thống kê trước khi xử lý đơn 51: Doanh thu tổng 24.275.000 đ, Lãi ròng 1.575.000 đ, Chi phí 800.000 đ, Tổng đơn đã bán 42, Đã thu 11.750.000 đ, Chưa thu 12.525.000 đ. Thẻ: Chờ xác nhận 9, Đóng gói 12, Đang giao 2, Hoàn thành 19, Đã hủy 7, Khách trả hàng 0.

Sau khi đơn 51 sang Khách trả hàng: Doanh thu tổng 23.775.000 đ, Lãi ròng 2.575.000 đ, Chi phí 800.000 đ, Tổng đơn đã bán 41, Đã thu 11.750.000 đ, Chưa thu 12.025.000 đ. Thẻ: Chờ xác nhận 8, Đóng gói 12, Đang giao 2, Hoàn thành 19, Đã hủy 7, Khách trả hàng 1. Chưa đọc lại dashboard sau đơn 52.

## Khách

| Case | Kết quả | Việc đã thấy |
| --- | --- | --- |
| KH-AUTH-01 | Blocked | Không có nút đăng ký để gửi. `/dang-ky` chuyển sang form đăng nhập. |
| KH-AUTH-02 | Fail | `/dang-ky` ra `/dang-nhap` và vẫn có ô email, mật khẩu. Không thấy “Đăng ký đã đóng”. |
| KH-AUTH-03 | Blocked | Không có tài khoản role `user` để đăng nhập trên form. |
| KH-AUTH-04 | Pass | `khong-co@example.com` / mật khẩu sai: “Invalid email or password”. Câu này không nói email có tồn tại hay không. |
| KH-AUTH-05 | Pass một phần | Email không có và `tai.tran@taptot.vn` cùng câu “If the email exists, a password reset link has been sent.” Hiệu lực token không có chỗ xem trên UI. |
| KH-SHOP-01 | Fail | `/mua-dung-cu` hiện ba kit đang bán. `/mua-dung-cu/dumbbell` đổi URL sang `/mua-dung-cu/ta-don` nhưng thân trang kẹt “Đang tải sản phẩm…”. `GET /api/v1/shop/products/ta-don` trả 404. |
| KH-SHOP-02 | Pass | Tăng số lượng lên 2, dòng 1.000.000 đ, Xóa ra “Giỏ hàng trống”, thêm lại một kit. |
| KH-SHOP-03 | Pass | Hai đơn COD. Trang thành công hiện mã `TAPTOT-` và tổng 500.000 đ, không QR, không số tài khoản, không vào trang thanh toán. Đơn 52: 201, `awaiting_confirm`, `payment_status=cod`, ship 0. |
| KH-SHOP-04 | Blocked | Đơn đã đặt là số lượng 1. Chưa đặt số lượng 2 để thấy hai mã `TT-`. Trang thành công chỉ hiện số quà trên URL (`gifts=1`), không hiện mã tem. |
| KH-SHOP-05 | Chưa bấm | Chưa gửi các SĐT sai trên form. Ô điện thoại `maxLength` 10. |
| KH-SHOP-06 | Chưa bấm | Chưa gửi tên ngắn. |
| KH-SHOP-07 | Pass một phần | Phường Bến Nghé không có trong danh sách Hà Nội. Đơn đặt được với Thành phố Hà Nội và Phường Hoàn Kiếm, quận để trống. Chưa thử thiếu tỉnh hoặc thiếu phường. |
| KH-SHOP-08 | Chưa bấm | |
| KH-SHOP-09 | Pass | Chưa tick điều khoản thì nút Tiếp tục không bấm được. |
| KH-SHOP-10 | Chưa bấm | |
| KH-SHOP-11 | Chưa bấm | |
| KH-SHOP-12 | Pass | Mã `SAIMAMA`: “Mã giảm giá không hợp lệ”. Đơn COD sau đó không gắn promo, tổng vẫn 500.000 đ. |
| KH-SHOP-13 | Blocked | Giỏ UI không gửi hai dòng cùng một sản phẩm trong một request. |
| KH-SHOP-14 | Chưa bấm | |
| KH-SHOP-15 | Blocked | Trang chuyển đi sau lần gửi thành công. Không có chỗ bấm header idempotency. Chưa thấy hai đơn từ một lần bấm gửi. |
| KH-SHOP-16 | Blocked | Không có chỗ sửa Idempotency-Key trên UI. |
| KH-SHOP-17 | Blocked | Không có chỗ nhập key trên UI. |
| KH-PAY-01 | Pass | Tra cứu đơn COD hiện “Chờ xác nhận”, không có nút “tôi đã thanh toán”. Admin hiện “COD / COD” sau khi hoàn thành. |
| KH-PAY-02 | Ngoài phạm vi | Chuyển khoản. |
| KH-PAY-03 | Pass | Đúng `0901234567` và `TAPTOT-5SIJ5`: “Chờ xác nhận · 500.000 ₫”, có dòng hàng. Không QR. |
| KH-PAY-04 | Pass | `0900000000` + mã đúng: “Không tìm thấy đơn hàng…”. Không hiện tên và tiền. Ô trống: “Nhập số điện thoại.” Chưa thử mã sai định dạng. |
| KH-PAY-05 | Pass một phần | Cùng SĐT có `TAPTOT-5SIJ5` và `TAPTOT-4ATTG`. Chỉ tra cứu mã thứ nhất trên UI. |
| KH-PAY-06 | Blocked | Ô điện thoại cắt `84901234567` còn `8490123456`. Không nhập được chuỗi 11 số trên UI. |
| KH-PAY-07 | Ngoài phạm vi | Webhook SePay. |
| KH-PAY-08 | Ngoài phạm vi | Webhook SePay. |
| KH-PROMO-01 | Blocked | Không có mã CTV dùng được. CTV tạo trong lượt này đang “Chưa tạo mã”. Đơn COD không mã vẫn đặt được. |
| KH-PROMO-02 | Blocked | Không có vé sự kiện để gắn vào giỏ. |
| KH-PROMO-03 | Blocked | Không có vé 100%. |
| KH-PROMO-04 | Blocked | Không có vé giả hoặc vé đã dùng trên form giỏ. |
| KH-PROMO-05 | Chưa bấm | Trang sự kiện mở được, chưa bấm finish rep. |
| KH-REDEEM-01 | Blocked | Không có ô tra cứu mã tem trên các trang đã mở. |
| KH-REDEEM-02 | Blocked | Wizard 100 ngày mở modal “MÃ KÍCH HOẠT” và không cho tiếp khi chưa có mã. Mã đơn 51 đã hủy. Không đổi mã đơn 52 vì đơn đã bị nhảy sang Hoàn thành. |
| KH-REDEEM-03 | Blocked | Chưa có mã đã đổi. |
| KH-REDEEM-04 | Pass một phần | Trả đơn 51 làm mã `TT-M82Q-WG5A` thành “Đã hủy”. Chưa có lịch đã redeem để thấy lịch bị xóa, và chưa có đơn B để đối chiếu. |
| KH-PLAN-01 | Blocked | Cổng 100 ngày đòi mã. Không vào được `/lich/{token}`. |
| KH-PLAN-02 | Chưa bấm | Modal mã đã hiện. Chưa gõ mã sai rồi bấm tiếp. |
| KH-PLAN-03 | Chưa bấm | Chưa mở `/tao-lich-tap/tu-tao`. |
| KH-PLAN-04 | Blocked | Không có chỗ gửi `POST /plans` challenge trên UI khách. |
| KH-PLAN-05 | Blocked | `/lich/nhapmon` không có nút Xuất PDF. |
| KH-PLAN-06 | Blocked | Trang nhập môn không có chỗ sửa nội dung lịch. |
| KH-FAM-01 | Pass một phần | Bắt đầu → Nhập môn → “Xem lịch tập” ra `/lich/nhapmon`, tiêu đề “Nhập môn · 28 ngày”. Tab Tổng quan và Lịch tập mở được. Captcha và device id không có chỗ xem. |
| KH-FAM-02 | Blocked | Không có chỗ xem bộ đếm device/IP. |
| KH-FAM-03 | Chưa bấm | |
| KH-CONTENT-01 | Pass một phần | Có heading, không trang lỗi: trang chủ, Kho bài tập (159 bài, có Chống đẩy), Kho thực phẩm Việt, Cách nấu, Kho kiến thức, máy tính calo (BMI 22.5, 1.918 kcal/ngày), Về TAPTOT, Sự kiện, Thử thách 100 ngày. Chưa mở hai trang sự kiện con và `/mon-truyen-thong`. |
| KH-CONTENT-02 | Pass | `/lien-he`: “Đăng ký tư vấn thành công”. Lead hiện trong admin trạng thái Mới. Chưa gửi goal lạ. |
| KH-CONTENT-03 | Pass | Góp ý Lịch tập, link trống: trình duyệt chặn vì ô bắt buộc. Nội dung “abc”: “String should have at least 5 characters”. Nội dung dài: “Đã gửi góp ý”. |
| KH-CONTENT-04 | Chưa bấm | Chưa đối chiếu bài riêng của HLV trên ô tìm khách. |
| KH-TRACK-01 | Pass | Cùng luồng KH-PAY-03. Đúng cặp thì thấy trạng thái và tiền. |
| KH-TRACK-02 | Pass | Cùng luồng KH-PAY-04. Sai cặp thì không thấy tên và tiền. |

Khách mở `/tai-khoan/quan-tri` bị đẩy về `/dang-nhap?next=%2Ftai-khoan%2Fquan-tri`. Pass.

## Admin

| Case | Kết quả | Việc đã thấy |
| --- | --- | --- |
| AD-AUTH-01 | Pass | Vào shell, tab mặc định Thống kê. Danh mục và Tài khoản đóng. Bấm tên nhóm thì xổ đủ bài tập, thức ăn, bài nấu, dụng cụ, kho kiến thức, và Lịch của tôi, Đổi mật khẩu, Tạo HLV, Cộng tác viên. Có sản phẩm, đơn hàng, tư vấn, nội dung web. |
| AD-AUTH-02 | Pass | Lưu Điều khoản khi cookie bước xác nhận đã hết: modal “Xác nhận quản trị”, “Nhập lại mật khẩu để sửa catalog / shop.” Bản công khai không đổi. |
| AD-AUTH-03 | Chưa bấm | Chưa gửi mật khẩu sai trên modal. |
| AD-AUTH-04 | Blocked | Form đổi mật khẩu mở được và có câu sẽ phải đăng nhập lại. Không gửi, vì đổi mật khẩu admin đang đăng nhập sẽ thu hồi session. |
| AD-STAFF-01 | Pass một phần | “Đã tạo HLV qa.hlv2211@example.com.” Chưa đăng nhập tài khoản đó để xem `email_verified`. |
| AD-STAFF-02 | Blocked | Form tạo HLV không có lựa chọn role admin. Chưa gửi mật khẩu yếu. |
| AD-STAFF-03 | Pass một phần | “Đã tạo cộng tác viên qa.ctv2211@example.com.” Dòng hiện “Chưa tạo mã”, giảm 10, 0 đơn. Chưa bấm gán mã và chưa bấm lần hai. |
| AD-STAFF-04 | Blocked | Chưa có hai mã trùng để gán. |
| AD-STAFF-05 | Chưa bấm | Có nút Sửa trên dòng CTV. Chưa sửa. |
| AD-STAFF-06 | Blocked | CTV mới có 0 đơn. Không bấm Xóa. |
| AD-ORDER-01 | Pass | Lọc “COD” còn đơn COD (`TAPTOT-5SIJ5`, `TAPTOT-FDNIK`, …). Hai đơn “QA Transfer” biến khỏi list. F5 trả lọc về “Mọi thanh toán”. Chưa lọc theo ngày. Method lạ không có trên dropdown. |
| AD-ORDER-02 | Pass | `TAPTOT-5SIJ5`: Chờ xác nhận → Đang đóng gói → Đang giao → Hoàn thành. Mỗi bước chữ trên dòng đổi theo. Vẫn “COD / COD”. Giá dòng 500.000 đ. |
| AD-ORDER-03 | Fail | Dropdown của `TAPTOT-4ATTG` lúc Chờ xác nhận có sẵn Đang giao và Hoàn thành. Chọn Hoàn thành rồi xác nhận mật khẩu: huy hiệu thành “Hoàn thành”. Đúng bug đã biết, expected vẫn là bị từ chối. Chưa thử đi lùi Đang giao → Đóng gói. |
| AD-ORDER-04 | Blocked | Đơn dùng được đã bị nhảy sang Hoàn thành nên không còn nút “Hủy + hoàn kho”. Không hủy đơn của người khác. |
| AD-ORDER-05 | Pass | Đơn Hoàn thành không còn select trạng thái và không còn “Hủy + hoàn kho”. Chỉ còn “Khách trả hàng” và “In bìa”. |
| AD-ORDER-06 | Pass một phần | Đơn 51 đã Hoàn thành, bấm “Khách trả hàng” không hộp xác nhận thêm. Trạng thái “Khách trả hàng”, mã tem “Đã hủy”, giá và COD giữ nguyên. Sau đó trang sản phẩm lại “Còn 15”. Chưa thử trả từ Đang giao, và chưa thử trả từ Đóng gói để thấy bị từ chối. |
| AD-ORDER-07 | Chưa bấm | |
| AD-ORDER-08 | Blocked | Không thấy nút cập nhật hàng loạt trên list đã mở. |
| AD-ORDER-09 | Pass | Dropdown giao hàng không có mục tự gán đã thanh toán. COD giữ “COD / COD” cả sau Hoàn thành. Nhánh `awaiting_transfer` ngoài phạm vi. |
| AD-PRINT-01 | Pass một phần | “In bìa” tải `bia-TAPTOT-5SIJ5.pdf`. Đơn số lượng 1 nên không đối chiếu hai tem. Không thấy nút PNG riêng trên dòng. |
| AD-CAT-01 | Pass một phần | Tạo dụng cụ 510, sửa tên “QA band sua”, bỏ “Đang hiện”. List admin lọc “Đã ẩn” vẫn thấy dòng. Bộ lọc bài tập của khách không có “QA band sua”. Chưa ẩn một bài tập. |
| AD-CAT-02 | Chưa bấm | Chưa thêm hoặc ngừng dùng món ăn. |
| AD-CAT-03 | Chưa bấm | Chưa sửa giá sản phẩm không phải kit. Hai đơn COD vẫn hiện 500.000 đ, đúng giá lúc mua, nhưng chưa có lần đổi giá sau đơn. |
| AD-CAT-04 | Blocked | Không bấm xóa ba kit chuẩn. |
| AD-STATS-01 | Fail | Sau khi trả đơn 500.000 đ, thẻ Doanh thu tổng giảm đúng 500.000 đ (24.275.000 → 23.775.000) và Tổng đơn đã bán giảm 1. Expected của case là đơn returned vẫn nằm trong GMV. |
| AD-STATS-02 | Fail | Cùng lần trả đó, Lãi ròng tăng từ 1.575.000 đ lên 2.575.000 đ. Expected là lợi nhuận bỏ đơn trả, không tăng thêm 1.000.000 đ. |
| AD-STATS-03 | Pass | Chỉ nhánh Chờ xác nhận. Thẻ giảm từ 9 xuống 8 sau khi đơn 51 rời trạng thái này. Đơn Hoàn thành không nằm trong thẻ đó. Không tạo đơn chờ chuyển khoản. |
| AD-STATS-04 | Blocked | Không vào workspace HLV hoặc CTV. |
| AD-LEAD-01 | Pass một phần | Lead vừa gửi: Mới → Đã liên hệ → Chốt. Ghi chú còn sau khi đóng và mở lại dòng. Chưa đưa một lead khác sang Không chốt. |
| AD-PLAN-01 | Pass một phần | “Lịch của tôi” mở được, “Đang có 0 lịch”. Chưa có lịch của HLV khác để thấy admin đọc được lịch đó. |

Nội dung web: tab Ảnh và video đang giữ video `EngW7tLk6R8`. Tab Chính sách mở được Điều khoản. Chưa thấy chữ mới trên trang công khai vì Lưu dừng ở modal mật khẩu. Không bấm Khôi phục vì bản đã lưu không đổi.

## Việc còn trên máy

- Dụng cụ 510 đang ẩn, tên “QA band sua”.
- Hai tài khoản `qa.hlv2211@example.com` và `qa.ctv2211@example.com` đã tạo, chưa đăng nhập.
- Đơn `TAPTOT-4ATTG` đang Hoàn thành. Đơn `TAPTOT-5SIJ5` đang Khách trả hàng.
- Form Điều khoản trên cửa sổ admin có thể còn chữ `QA2211` chưa lưu. Trang `/dieu-khoan` không có chữ đó.
- Không đổi mật khẩu admin. Không sửa code sản phẩm.
