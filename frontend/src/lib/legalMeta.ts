/** Shared legal routes and the registered household business. */

import { BRAND_NAME, CONTACT_EMAIL, CONTACT_ZALO_DISPLAY } from "@/lib/brand";

export const TERMS_HREF = "/dieu-khoan";
export const PRIVACY_HREF = "/chinh-sach-bao-mat";
export const SALES_POLICY_HREF = "/chinh-sach-ban-hang";
export const PAYMENT_POLICY_HREF = "/chinh-sach-thanh-toan";
export const COMPLAINT_HREF = "/khieu-nai";
export const OPERATOR_HREF = "/thong-tin-don-vi";

/** Display brand. The registered household name is LEGAL_ENTITY_NAME. */
export const LEGAL_BRAND = BRAND_NAME;

/** Tên hộ kinh doanh trên giấy chứng nhận đăng ký. */
export const LEGAL_ENTITY_NAME = "HỘ KINH DOANH TẬP TỐT";

/** Mã số hộ kinh doanh trên giấy chứng nhận. */
export const LEGAL_TAX_ID = "015202005010";

/** Trụ sở trên giấy chứng nhận đăng ký hộ kinh doanh. */
export const LEGAL_ADDRESS =
  "Số 6 Ngách 1 Ngõ 182, Đường Nguyễn Quang Bích, tổ Pú Chạng, Phường Nghĩa Lộ, Tỉnh Lào Cai, Việt Nam";

export const LEGAL_CONTACT_EMAIL = CONTACT_EMAIL;
export const LEGAL_CONTACT_ZALO = CONTACT_ZALO_DISPLAY;

export type LegalSection = {
  id: string;
  title: string;
  paragraphs: string[];
  bullets?: string[];
};
