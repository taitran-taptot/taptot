import {
  LEGAL_BRAND,
  LEGAL_CONTACT_EMAIL,
  LEGAL_CONTACT_ZALO,
} from "@/lib/legalMeta";
import type { LegalSection } from "@/lib/legalMeta";

export const SALES_POLICY_TITLE = "Chính sách bán hàng, giao nhận và đổi trả";
export const SALES_POLICY_UPDATED_LABEL = "Cập nhật lần cuối: Ngày 29 tháng 11 năm 2026.";
export const SALES_POLICY_VERSION = "2026-11-29";

export const SALES_POLICY_INTRO =
  `Chính sách này áp dụng khi bạn đặt phụ kiện thể thao trên gian hàng của ${LEGAL_BRAND}. Bạn điền họ tên, số điện thoại và địa chỉ giao hàng. Hãy giữ mã đơn dạng TAPTOT-xxxxx để tra cứu. Cách trả tiền và hoàn tiền nằm ở Chính sách thanh toán, hoàn tiền.`;

export const SALES_POLICY_SECTIONS: LegalSection[] = [
  {
    id: "1",
    title: "Phạm vi",
    paragraphs: [
      "Áp dụng cho đơn phụ kiện do TAPTOT tự bán, gồm cả đơn có mã giảm giá hoặc ưu đãi từ thử thách thể lực.",
      "Lịch tập và thực đơn không phải hàng hóa trong chính sách này. Cách cung cấp và thời hạn xem các nội dung đó nằm ở Chính sách thanh toán, hoàn tiền và Điều khoản dịch vụ.",
    ],
  },
  {
    id: "2",
    title: "Đặt hàng và xác nhận",
    paragraphs: [
      "Bạn chọn sản phẩm, đưa vào giỏ, điền họ tên, số điện thoại, địa chỉ giao hàng và chọn chuyển khoản ngân hàng hoặc COD. Khi đặt thành công, hệ thống ghi nhận đơn và trừ tồn kho.",
      "Đơn được ghi nhận khi hệ thống cấp mã TAPTOT-xxxxx. Giá là giá trên trang sản phẩm tại lúc đặt và được giữ cho đơn đó. Tra cứu tại trang Tra cứu đơn hàng bằng đúng số điện thoại và mã đơn.",
      "TAPTOT chỉ từ chối hoặc hủy đơn đã cấp mã khi hết hàng thực tế, đơn chuyển khoản chưa được thanh toán quá 48 giờ kể từ lúc cấp mã, không liên hệ được để giao, bạn yêu cầu hủy trong giai đoạn còn được hủy, hoặc khi có dấu hiệu gian lận. Đơn đã thu tiền mà TAPTOT hủy thì được hoàn theo Chính sách thanh toán, hoàn tiền.",
      "Bạn có thể xin hủy khi đơn còn ở trạng thái Chờ xác nhận, bằng email hoặc Zalo kèm mã đơn. Sau khi đơn sang Đang đóng gói, việc hủy chỉ thực hiện nếu hàng chưa giao cho đơn vị vận chuyển.",
      "Nếu giá niêm yết thấp hơn giá đúng vì lỗi hiển thị, TAPTOT báo trước khi giao. Bạn chọn giữ đơn theo giá đã trả hoặc hủy để được hoàn tiền. TAPTOT không tự thu thêm khoản chênh lệch.",
      "Bạn sửa được địa chỉ và số điện thoại khi đơn còn Chờ xác nhận, hoặc khi đơn đang ở Đang đóng gói nhưng hàng chưa giao cho đơn vị vận chuyển. Gửi nội dung cần sửa qua email hoặc Zalo kèm mã đơn.",
      "Phiếu ưu đãi thử thách được ghi đã dùng khi đơn được cấp mã. Hủy đơn không làm phiếu đó dùng lại được. Mã giảm giá của cộng tác viên vẫn dùng cho đơn sau. Mã kích hoạt lịch gắn với đơn bị thu hồi khi đơn bị hủy.",
      `Hỗ trợ thêm: ${LEGAL_CONTACT_EMAIL} hoặc Zalo ${LEGAL_CONTACT_ZALO}.`,
    ],
  },
  {
    id: "3",
    title: "Giá, phạm vi giao và thời gian xử lý",
    paragraphs: [
      "Giá và số lượng còn lại là số hiển thị trên trang sản phẩm lúc bạn đặt. Nếu hết hàng hoặc tồn kho lệch, chúng tôi báo và đề xuất chờ hàng, đổi sản phẩm hoặc hủy đơn. Đơn đã thu tiền thì được hoàn theo Chính sách thanh toán, hoàn tiền.",
      "Đơn do hệ thống tạo hiện có phí vận chuyển bằng không đồng, tức miễn phí giao hàng, trừ khi trang sản phẩm hoặc thông báo của chiến dịch ghi mức phí khác.",
      "TAPTOT giao tới địa chỉ tại Việt Nam mà trang đặt hàng nhận. Bạn chịu trách nhiệm về địa chỉ và số điện thoại đã gửi. Nếu giao không được vì thông tin sai hoặc người nhận không nghe máy sau các lần liên hệ hợp lý, TAPTOT được hủy đơn theo mục Đặt hàng và xác nhận.",
      "Trong giờ làm việc, đơn được xác nhận trong 1 ngày làm việc. Đóng gói trong 1 đến 2 ngày làm việc sau khi đơn COD được xác nhận, hoặc sau khi đơn chuyển khoản được ghi nhận đã vào tài khoản.",
      "Thời gian đơn vị vận chuyển đi trên đường là ước tính theo khu vực, được báo khi xác nhận đơn, và không phải cam kết đến đúng một ngày.",
      "Nếu hàng thất lạc sau mốc ước tính đã báo, TAPTOT tra cứu với đơn vị vận chuyển và báo bạn. Không tìm thấy hàng thì TAPTOT gửi lại hoặc hoàn số tiền đã thu cho phần hàng đó.",
      "Hàng bị hỏng do đơn vị vận chuyển được xử lý theo mục Đổi trả và bảo hành. TAPTOT đứng ra giải quyết với bạn, rồi tự làm việc với đơn vị vận chuyển.",
      "Khi nhận hàng, bạn được kiểm đếm và xem ngoại quan. Nếu thiếu hàng hoặc hàng móp, rách, bạn báo TAPTOT kèm ảnh.",
    ],
  },
  {
    id: "4",
    title: "Giao nhận",
    paragraphs: [
      "Trạng thái đơn đi theo thứ tự: Chờ xác nhận, Đang đóng gói, Đang giao, Hoàn thành. Ngoài luồng này, đơn có thể ở trạng thái Đã hủy hoặc Khách trả hàng.",
      "Thời điểm xác nhận, đóng gói và thời gian vận chuyển ước tính nằm ở mục Giá, phạm vi giao và thời gian xử lý. Thời điểm bạn phải trả tiền phụ thuộc cách thanh toán đã chọn và được mô tả ở Chính sách thanh toán, hoàn tiền.",
    ],
  },
  {
    id: "5",
    title: "Đổi trả và bảo hành",
    paragraphs: [
      "Với hàng lỗi của nhà sản xuất, giao sai mẫu, giao sai số lượng hoặc hỏng do vận chuyển, hãy liên hệ trong 7 ngày kể từ khi nhận hàng để đi theo cam kết nhanh của gian hàng. Đây là cam kết của gian hàng, không phải hạn chót của quyền theo luật.",
      "Cam kết 7 ngày không thay thế quyền của bạn đối với hàng khuyết tật, hàng không đúng mô tả hoặc hàng không bảo đảm chất lượng theo luật bảo vệ người tiêu dùng.",
      "Hàng đứt, bung, gãy hoặc hỏng kết cấu sau khi dùng đúng hướng dẫn không bị từ chối chỉ vì đã quá 7 ngày. Trường hợp đó được xử lý như hàng khuyết tật hoặc theo phần bảo hành của nhóm sản phẩm.",
      "Thiếu chốt, ren, dây, neo hoặc linh kiện trong hộp thì TAPTOT giao bổ sung linh kiện. Chỉ đổi cả sản phẩm khi không còn linh kiện để bổ sung.",
      "Bạn mở bao bì để kiểm tra hàng thì vẫn được đổi nếu hàng lỗi hoặc giao sai. Việc đã mở bao bì không phải lý do từ chối các trường hợp đó.",
      "TAPTOT không nhận đổi chỉ vì bạn đổi ý, không còn muốn mua, trừ khi luật bắt buộc.",
      "Ảnh, video và bao bì giúp TAPTOT xử lý nhanh. Việc chưa giữ bao bì hoặc chưa gửi được video không phải lý do duy nhất để từ chối hàng lỗi, hàng không đúng mô tả hoặc hàng khuyết tật.",
      "Không đổi trả theo cam kết 7 ngày nếu hàng đã dùng sai hướng dẫn, vượt tải trọng an toàn, hao mòn tự nhiên, hoặc hỏng do người dùng. Trường hợp này không xóa quyền đối với lỗi vốn có của hàng.",
      "Combo được đổi hoặc bảo hành theo từng sản phẩm thành phần. TAPTOT không buộc trả cả combo nếu các món còn lại đúng và vẫn dùng được.",
      "Nếu hết hàng để đổi, TAPTOT hoàn số tiền của phần không đổi được trong 7 ngày làm việc theo Chính sách thanh toán, hoàn tiền, hoặc đổi mẫu khác nếu bạn đồng ý và hai bên chốt chênh lệch qua email hoặc Zalo.",
      "Khi lỗi thuộc TAPTOT, nhà sản xuất hoặc đơn vị vận chuyển, TAPTOT chịu phí vận chuyển hai chiều của việc đổi trả đó.",
      "Bảo hành áp dụng khi điều kiện được ghi trên bao bì, trên trang sản phẩm, khi hai bên đã thỏa thuận, hoặc khi pháp luật bắt buộc. Trang này chưa ấn định một số tháng chung cho mọi dụng cụ. Số tháng, nếu có, là số ghi trên đúng sản phẩm hoặc trang sản phẩm đó.",
      "Khi sản phẩm đang trong thời hạn bảo hành đã công bố, TAPTOT sửa, đổi linh kiện hoặc đổi sản phẩm. Nếu không sửa được hoặc không còn hàng thay, TAPTOT hoàn tiền phần sản phẩm đó. Chi phí gửi hàng trong bảo hành đã công bố do TAPTOT chịu.",
    ],
    bullets: [
      "Dây kháng lực: được xem xét khi đứt, rách hoặc bong lớp trong giới hạn giãn và tải đã công bố. Không bảo hành nếu kéo quá vạch, bị cắt, hoặc hỏng vì nắng hay hóa chất.",
      "Tạ đơn lắp ráp: được xem xét khi ren, chốt hoặc kết cấu gãy dù đã khóa đúng cách. Không bảo hành nếu bánh tạ rơi vì chưa siết chốt hoặc vì thả tạ.",
      "Vòng treo: được xem xét khi vòng nứt, đứt dây hoặc khóa trượt dù đã treo đúng điểm neo và đúng tải. Không bảo hành nếu neo vào cửa hoặc kết cấu không đủ chịu lực.",
      "Xà đơn: được xem xét khi mối hàn, khung hoặc bulông của chính xà hỏng dù đã lắp đúng loại tường và đúng tải. Không bảo hành nếu tường yếu, tắc kê không đúng khuyến cáo, hoặc dùng sai hướng chịu lực.",
      "Combo: bảo hành từng món thành phần theo quy tắc của món đó, không bảo hành cả bộ chỉ vì một món.",
    ],
  },
  {
    id: "6",
    title: "An toàn khi dùng và thu hồi hàng",
    paragraphs: [
      "Mỗi sản phẩm có hướng dẫn lắp, giới hạn tải, cách kiểm tra trước buổi tập và dấu hiệu phải ngừng dùng. Giới hạn tải trên trang sản phẩm là mức TAPTOT công bố cho đúng mẫu đang bán.",
      "Bạn không dùng quá mức tải đã công bố, không lắp vào tường hoặc điểm neo chưa được xác định là chịu được tải, và ngừng dùng khi thấy sờn, nứt, trượt khóa, lỏng mối hàn hoặc biến dạng. Hướng dẫn này không thay cho việc kiểm tra thực tế tại nơi lắp.",
      "Khi phát hiện khuyết tật có thể gây chấn thương, TAPTOT ngừng bán mẫu đó, giữ hàng còn trong kho, báo khách đã mua cùng mẫu, và đổi hoặc thu hồi.",
    ],
  },
  {
    id: "7",
    title: "Mã ưu đãi và thử thách",
    paragraphs: [
      "Mã giảm giá của cộng tác viên do TAPTOT cấp, mỗi cộng tác viên một mã. Bạn nhập mã khi đặt phụ kiện. Mức giảm là phần trăm trên tiền hàng tại lúc đặt và được giữ cho đơn đó. Cộng tác viên được đưa mã này cho người mua. Không giả mạo mã.",
      "Nếu cùng một đơn có cả ưu đãi thử thách và mã cộng tác viên, hai mức giảm tính trên tiền hàng rồi cộng lại. Số tiền phải trả không thấp hơn không đồng.",
      "Mã kèm sản phẩm dùng một lần để tạo lịch, không trừ tiền hàng. Không bán lại, không chuyển nhượng trái phép. Mã này bị thu hồi khi đơn bị hủy.",
      "Ưu đãi từ thử thách chống đẩy hoặc plank dựa trên kết quả phiên đã ghi và phiếu đã ký. Áp dụng trên giỏ hàng, tối đa một lần cho một đơn, trong thời hạn ghi trên phiếu, không chuyển nhượng. Phiếu được ghi đã dùng khi đơn được cấp mã và không dùng lại được khi đơn bị hủy. Đóng trình duyệt thì phiếu trên máy có thể mất. Hệ thống từ chối phiếu hết hạn, giả hoặc đã dùng.",
    ],
  },
  {
    id: "8",
    title: "Khiếu nại",
    paragraphs: [
      `Khiếu nại về đơn, giao hàng, đổi trả hoặc hàng có dấu hiệu mất an toàn: ${LEGAL_CONTACT_EMAIL} hoặc Zalo ${LEGAL_CONTACT_ZALO}. Các bước xử lý nằm ở trang Khiếu nại.`,
      `Phiên bản chính sách: ${SALES_POLICY_VERSION}. Bản mới được đăng trên trang này. Đơn đã cấp mã được thực hiện theo bản chính sách đang đăng tại thời điểm cấp mã, trừ khi luật hoặc thỏa thuận sau đó có lợi hơn cho bạn.`,
    ],
  },
];
