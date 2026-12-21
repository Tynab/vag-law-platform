"use client";

import { useEffect, useState } from "react";
import {
  Activity as ActivityIcon,
  FileCheck2,
  FilePen,
  FilePlus2,
  FileWarning,
  LogIn,
  LogOut,
  RotateCcw,
  MessageSquareText,
  Trash2,
  UserPlus,
} from "lucide-react";
import { api } from "@/lib/api";
import type { Activity } from "@/lib/types";
import { PageHeading } from "@/components/page-heading";

const meta: Record<string, { label: string; icon: typeof ActivityIcon; color: string }> = {
  "user.registered": {
    label: "Tạo tài khoản",
    icon: UserPlus,
    color: "bg-violet-100 text-violet-700",
  },
  "user.logged_in": { label: "Đăng nhập", icon: LogIn, color: "bg-blue-100 text-blue-700" },
  "user.logged_out": { label: "Đăng xuất", icon: LogOut, color: "bg-slate-100 text-slate-700" },
  "document.uploaded": {
    label: "Tải tài liệu",
    icon: FilePlus2,
    color: "bg-amber-100 text-amber-700",
  },
  "document.processed": {
    label: "Lập chỉ mục hoàn tất",
    icon: FileCheck2,
    color: "bg-emerald-100 text-emerald-700",
  },
  "document.failed": {
    label: "Lập chỉ mục thất bại",
    icon: FileWarning,
    color: "bg-red-100 text-red-700",
  },
  "document.metadata_updated": {
    label: "Cập nhật metadata",
    icon: FilePen,
    color: "bg-teal-100 text-teal-700",
  },
  "document.reprocess_requested": {
    label: "Yêu cầu xử lý lại",
    icon: RotateCcw,
    color: "bg-orange-100 text-orange-700",
  },
  "document.deleted": { label: "Xóa tài liệu", icon: Trash2, color: "bg-red-100 text-red-700" },
  "knowledge.queried": {
    label: "Truy vấn tri thức",
    icon: MessageSquareText,
    color: "bg-cyan-100 text-cyan-700",
  },
};
export default function ActivityPage() {
  const [items, setItems] = useState<Activity[]>([]);
  useEffect(() => {
    api<Activity[]>("/activities")
      .then(setItems)
      .catch(() => {});
  }, []);
  return (
    <>
      <PageHeading
        eyebrow="Audit trail"
        title="Hoạt động hệ thống"
        description="Lịch sử nghiệp vụ được lưu trong PostgreSQL để theo dõi ingestion và truy vấn."
      />
      <div className="card p-5 md:p-7">
        <div className="relative before:absolute before:left-[19px] before:top-4 before:bottom-4 before:w-px before:bg-[#dfe3dd] space-y-1">
          {items.map((item) => {
            const view = meta[item.action] ?? {
              label: item.action,
              icon: ActivityIcon,
              color: "bg-gray-100 text-gray-700",
            };
            const Icon = view.icon;
            return (
              <div key={item.id} className="relative flex gap-4 py-4">
                <span
                  className={`relative z-10 h-10 w-10 shrink-0 rounded-full grid place-items-center ${view.color}`}
                >
                  <Icon size={17} />
                </span>
                <div className="pt-1">
                  <p className="font-semibold">{view.label}</p>
                  <p className="text-sm text-[#5f6a63] mt-1">
                    {typeof item.details.filename === "string"
                      ? item.details.filename
                      : item.resource_type}{" "}
                    · {new Date(item.created_at).toLocaleString("vi-VN")}
                  </p>
                </div>
              </div>
            );
          })}
          {!items.length && <p className="text-center text-[#5f6a63] py-12">Chưa có hoạt động.</p>}
        </div>
      </div>
    </>
  );
}
