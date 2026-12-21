"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Boxes, FileCheck2, Files, MessageSquareText, Plus, ScanSearch } from "lucide-react";
import { api } from "@/lib/api";
import { legalStatusLabel } from "@/lib/labels";
import type { DocumentItem, Stats } from "@/lib/types";
import { PageHeading } from "@/components/page-heading";
import { StatusPill } from "@/components/status-pill";

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  useEffect(() => {
    Promise.all([api<Stats>("/activities/stats"), api<DocumentItem[]>("/documents?limit=5")])
      .then(([s, d]) => {
        setStats(s);
        setDocuments(d);
      })
      .catch(() => {});
  }, []);
  const cards = [
    { label: "Văn bản pháp lý", value: stats?.total_documents ?? "—", icon: Files },
    { label: "Sẵn sàng tra cứu", value: stats?.ready_documents ?? "—", icon: FileCheck2 },
    { label: "Legal chunks", value: stats?.total_chunks ?? "—", icon: Boxes },
    { label: "Lượt nghiên cứu", value: stats?.total_queries ?? "—", icon: MessageSquareText },
  ];
  return (
    <>
      <PageHeading
        eyebrow="Legal workspace"
        title="Trung tâm nghiên cứu pháp lý"
        description="Theo dõi văn bản scan từ ingestion đến trích dẫn Điều/Khoản/Điểm và kiểm chứng ảnh nguồn."
        action={
          <Link href="/documents" className="primary inline-flex gap-2 items-center">
            <Plus size={18} /> Thêm văn bản
          </Link>
        }
      />
      <section className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {cards.map(({ label, value, icon: Icon }) => (
          <div key={label} className="card p-5">
            <div className="flex justify-between">
              <span className="h-10 w-10 rounded-xl bg-[#e4eddf] text-[#176b4d] grid place-items-center">
                <Icon size={20} />
              </span>
              <span className="text-xs text-[#5f6a63]">Live</span>
            </div>
            <p className="text-3xl font-semibold mt-5">{value}</p>
            <p className="text-sm text-[#5f6a63] mt-1">{label}</p>
          </div>
        ))}
      </section>
      <section className="grid xl:grid-cols-[1.4fr_.6fr] gap-5 mt-5">
        <div className="card p-6">
          <div className="flex justify-between items-center mb-5">
            <h2 className="font-semibold text-xl">Văn bản gần đây</h2>
            <Link href="/documents" className="text-sm font-bold text-[#176b4d]">
              Xem tất cả
            </Link>
          </div>
          <div className="space-y-2">
            {documents.length ? (
              documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center gap-4 p-3 rounded-xl hover:bg-[#f4f6f1]"
                >
                  <div className="h-10 w-10 rounded-lg bg-[#e4eddf] grid place-items-center">
                    <Files size={18} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold truncate">
                      {doc.document_number || doc.title || doc.filename}
                    </p>
                    <p className="text-xs text-[#5f6a63]">
                      {legalStatusLabel(doc.legal_status)} · {doc.page_count} trang ·{" "}
                      {doc.chunk_count} chunks
                    </p>
                  </div>
                  <StatusPill status={doc.status} stale={doc.stale} />
                </div>
              ))
            ) : (
              <p className="text-sm text-[#5f6a63] py-8 text-center">Chưa có văn bản.</p>
            )}
          </div>
        </div>
        <div className="card p-6 bg-[#123c2e] text-white border-0">
          <ScanSearch className="text-[#dff2b0]" />
          <h2 className="text-2xl font-semibold mt-8">Căn cứ trước, nhận định sau.</h2>
          <p className="text-white/60 mt-3 text-sm leading-6">
            Legal VAG ưu tiên số hiệu và Điều/Khoản/Điểm, lọc theo mốc hiệu lực rồi đọc lại ảnh
            trang gốc trước khi hình thành kết quả nghiên cứu.
          </p>
          <Link href="/chat" className="inline-flex mt-7 text-[#dff2b0] font-bold text-sm">
            Bắt đầu nghiên cứu →
          </Link>
        </div>
      </section>
    </>
  );
}
