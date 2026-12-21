import clsx from "clsx";
const labels: Record<string, string> = {
  uploaded: "Đã tải lên",
  processing: "Đang xử lý",
  ready: "Sẵn sàng",
  failed: "Thất bại",
  deleting: "Đang xóa",
};
export function StatusPill({ status, stale = false }: { status: string; stale?: boolean }) {
  return (
    <span
      className={clsx(
        "inline-flex px-2.5 py-1 rounded-full text-xs font-bold",
        stale && "bg-orange-100 text-orange-800",
        !stale && status === "ready" && "bg-emerald-100 text-emerald-800",
        !stale && status === "processing" && "bg-amber-100 text-amber-800",
        !stale && status === "uploaded" && "bg-blue-100 text-blue-800",
        !stale && (status === "failed" || status === "deleting") && "bg-red-100 text-red-800",
      )}
    >
      {stale ? "Bị treo" : (labels[status] ?? status)}
    </span>
  );
}
