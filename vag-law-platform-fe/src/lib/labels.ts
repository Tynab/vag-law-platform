import type { DocumentItem } from "./types";

export const legalStatusLabels: Record<DocumentItem["legal_status"], string> = {
  unknown: "Chưa xác minh",
  draft: "Dự thảo",
  effective: "Còn hiệu lực",
  partially_effective: "Hiệu lực một phần",
  expired: "Hết hiệu lực",
  repealed: "Đã bãi bỏ",
};

export const legalStatusColors: Record<DocumentItem["legal_status"], string> = {
  unknown: "bg-amber-100 text-amber-900",
  draft: "bg-slate-100 text-slate-700",
  effective: "bg-emerald-100 text-emerald-800",
  partially_effective: "bg-blue-100 text-blue-800",
  expired: "bg-orange-100 text-orange-800",
  repealed: "bg-red-100 text-red-800",
};

export const confidentialityLabels: Record<DocumentItem["confidentiality"], string> = {
  public: "Công khai",
  internal: "Nội bộ",
  confidential: "Mật",
  privileged: "Đặc quyền luật sư–khách hàng",
};

/** Vietnamese label for a legal status, falling back to the raw value for unknown codes. */
export function legalStatusLabel(status: string): string {
  return legalStatusLabels[status as DocumentItem["legal_status"]] ?? status;
}

export function confidentialityLabel(level: string): string {
  return confidentialityLabels[level as DocumentItem["confidentiality"]] ?? level;
}

/** Today's date in the browser's time zone as YYYY-MM-DD (toISOString would use UTC). */
export function localIsoDate(date = new Date()): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}
