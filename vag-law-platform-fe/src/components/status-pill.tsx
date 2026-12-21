import clsx from "clsx";
const labels: Record<string, string> = {
  uploaded: "Đã tải lên",
  processing: "Đang xử lý",
  ready: "Sẵn sàng",
  failed: "Thất bại",
};
export function StatusPill({ status }: { status: string }) {
  return (
    <span
      className={clsx(
        "inline-flex px-2.5 py-1 rounded-full text-xs font-bold",
        status === "ready" && "bg-emerald-100 text-emerald-800",
        status === "processing" && "bg-amber-100 text-amber-800",
        status === "uploaded" && "bg-blue-100 text-blue-800",
        status === "failed" && "bg-red-100 text-red-800",
      )}
    >
      {labels[status] ?? status}
    </span>
  );
}
