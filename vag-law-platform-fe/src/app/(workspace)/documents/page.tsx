"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useState } from "react";
import {
  Download,
  FileText,
  Pencil,
  RefreshCw,
  RotateCcw,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import {
  confidentialityLabel,
  confidentialityLabels,
  legalStatusColors,
  legalStatusLabels,
} from "@/lib/labels";
import type { DocumentItem } from "@/lib/types";
import { PageHeading } from "@/components/page-heading";
import { StatusPill } from "@/components/status-pill";

const PENDING_STATUSES: DocumentItem["status"][] = ["uploaded", "processing"];
const POLL_INTERVAL_MS = 8000;

function formatBytes(value: number) {
  return value < 1024 * 1024
    ? `${(value / 1024).toFixed(1)} KB`
    : `${(value / 1024 / 1024).toFixed(1)} MB`;
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [uploading, setUploading] = useState(false);
  const [editing, setEditing] = useState<DocumentItem | null>(null);
  const [uploadMeta, setUploadMeta] = useState({
    legal_status: "unknown",
    practice_area: "",
    matter_reference: "",
    confidentiality: "internal",
  });
  const load = useCallback(
    (options: { silent?: boolean } = {}) =>
      api<DocumentItem[]>("/documents")
        .then(setDocuments)
        .catch((error) => {
          // Background polling should not stack up a toast every few seconds.
          if (!options.silent) toast.error(error.message);
        }),
    [],
  );
  const hasPending = documents.some((doc) => PENDING_STATUSES.includes(doc.status));

  useEffect(() => {
    load();
  }, [load]);

  // Poll only while something is still being ingested.
  useEffect(() => {
    if (!hasPending) return;
    const timer = setInterval(() => load({ silent: true }), POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [hasPending, load]);

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    const form = new FormData();
    form.append("file", file);
    Object.entries(uploadMeta).forEach(([key, value]) => value && form.append(key, value));
    try {
      await api<DocumentItem>("/documents", { method: "POST", body: form });
      toast.success("Đã tiếp nhận văn bản; Legal VAG đang bóc tách Điều/Khoản/Điểm.");
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Upload thất bại");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  async function saveMetadata(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editing) return;
    // Send only the fields that changed, so an untouched legal status is not re-stamped as
    // verified and the document is not re-indexed for nothing.
    const payload: Record<string, string | null> = {};
    for (const [key, raw] of new FormData(event.currentTarget)) {
      const value = String(raw).trim() || null;
      const current = editing[key as keyof DocumentItem] ?? null;
      if (value !== current) payload[key] = value;
    }
    if (!Object.keys(payload).length) {
      setEditing(null);
      return;
    }
    try {
      const updated = await api<DocumentItem>(`/documents/${editing.id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      toast.success(
        updated.status === "uploaded"
          ? "Đã cập nhật metadata; văn bản đang được lập chỉ mục lại."
          : "Đã cập nhật metadata.",
      );
      setEditing(null);
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Không thể cập nhật");
    }
  }

  async function remove(id: string) {
    if (!confirm("Xóa raw file trên S3, vectors Pinecone và metadata pháp lý?")) return;
    try {
      await api(`/documents/${id}`, { method: "DELETE" });
      toast.success("Đã xóa văn bản.");
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Không thể xóa");
    }
  }

  async function reprocess(id: string) {
    try {
      await api<DocumentItem>(`/documents/${id}/reprocess`, { method: "POST" });
      toast.success("Đã đưa văn bản vào hàng xử lý lại.");
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Không thể xử lý lại");
    }
  }

  async function download(id: string) {
    try {
      const result = await api<{ url: string }>(`/documents/${id}/download`);
      window.open(result.url, "_blank", "noopener,noreferrer");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Không thể tải file");
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="Legal corpus"
        title="Kho văn bản pháp lý"
        description="Quản lý số hiệu, lĩnh vực, hồ sơ, bảo mật và trạng thái hiệu lực. Trạng thái hiệu lực phải được chuyên viên xác minh từ nguồn chính thức."
      />
      <section className="card p-5 mb-5 grid md:grid-cols-2 xl:grid-cols-5 gap-3 items-end">
        <label className="text-sm font-semibold">
          Trạng thái hiệu lực
          <select
            className="field mt-2"
            value={uploadMeta.legal_status}
            onChange={(e) => setUploadMeta({ ...uploadMeta, legal_status: e.target.value })}
          >
            {Object.entries(legalStatusLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm font-semibold">
          Lĩnh vực
          <input
            className="field mt-2"
            placeholder="Thuế, lao động..."
            value={uploadMeta.practice_area}
            onChange={(e) => setUploadMeta({ ...uploadMeta, practice_area: e.target.value })}
          />
        </label>
        <label className="text-sm font-semibold">
          Mã hồ sơ/vụ việc
          <input
            className="field mt-2"
            placeholder="MATTER-2026-001"
            value={uploadMeta.matter_reference}
            onChange={(e) => setUploadMeta({ ...uploadMeta, matter_reference: e.target.value })}
          />
        </label>
        <label className="text-sm font-semibold">
          Bảo mật
          <select
            className="field mt-2"
            value={uploadMeta.confidentiality}
            onChange={(e) => setUploadMeta({ ...uploadMeta, confidentiality: e.target.value })}
          >
            {Object.entries(confidentialityLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="primary inline-flex justify-center gap-2 items-center h-[46px]">
          <UploadCloud size={18} />
          {uploading ? "Đang tải..." : "Chọn PDF/ảnh"}
          <input
            type="file"
            accept="application/pdf,image/png,image/jpeg,image/webp"
            onChange={upload}
            disabled={uploading}
            hidden
          />
        </label>
      </section>
      <div className="card overflow-hidden">
        <div className="p-4 border-b flex items-center justify-between">
          <p className="text-sm text-[#68736c]">{documents.length} văn bản</p>
          <button onClick={() => load()} className="secondary flex items-center gap-2 text-sm">
            <RefreshCw size={15} /> Làm mới
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-[#68736c] bg-[#f3f4f0]">
              <tr>
                <th className="px-5 py-3">Văn bản</th>
                <th className="px-5 py-3">Hiệu lực</th>
                <th className="px-5 py-3">Phạm vi</th>
                <th className="px-5 py-3">Ingestion</th>
                <th className="px-5 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <tr key={doc.id} className="border-t border-[#e5e7e2] align-top">
                  <td className="px-5 py-4">
                    <div className="flex gap-3">
                      <FileText size={20} className="text-[#176b4d] shrink-0 mt-1" />
                      <div className="max-w-md">
                        <p className="font-semibold">{doc.title || doc.filename}</p>
                        <p className="text-xs text-[#176b4d] font-bold mt-1">
                          {doc.document_number || "Chưa nhận diện số hiệu"}
                        </p>
                        <p className="text-xs text-[#68736c] mt-1">
                          {doc.document_type || "Chưa phân loại"} ·{" "}
                          {doc.issuing_authority || "Chưa rõ cơ quan ban hành"}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-4">
                    <span
                      className={`inline-flex px-2.5 py-1 rounded-full text-xs font-bold ${legalStatusColors[doc.legal_status]}`}
                    >
                      {legalStatusLabels[doc.legal_status]}
                    </span>
                    <p className="text-xs text-[#68736c] mt-2">
                      Hiệu lực: {doc.effective_date || "chưa rõ"}
                    </p>
                    <p className="text-xs text-[#68736c]">
                      Hết hiệu lực: {doc.expiry_date || "chưa rõ"}
                    </p>
                    <p className="text-[11px] text-[#68736c] mt-1">
                      {doc.legal_status_verified_at
                        ? `Xác minh ${new Date(doc.legal_status_verified_at).toLocaleDateString("vi-VN")}`
                        : "Chưa có người xác minh"}
                    </p>
                  </td>
                  <td className="px-5 py-4">
                    <p>{doc.practice_area || "Chưa gán lĩnh vực"}</p>
                    <p className="text-xs text-[#68736c] mt-1">
                      {doc.matter_reference || "Không thuộc hồ sơ riêng"}
                    </p>
                    <p className="text-xs text-[#68736c]">
                      {confidentialityLabel(doc.confidentiality)}
                    </p>
                  </td>
                  <td className="px-5 py-4">
                    <StatusPill status={doc.status} />
                    <p className="text-xs text-[#68736c] mt-2">
                      {doc.page_count} trang · {doc.chunk_count} chunks ·{" "}
                      {formatBytes(doc.size_bytes)}
                    </p>
                    {doc.error_message && (
                      <p className="text-xs text-red-700 mt-1 max-w-xs">{doc.error_message}</p>
                    )}
                  </td>
                  <td className="px-5 py-4">
                    <div className="flex justify-end gap-1">
                      {doc.status === "failed" && (
                        <button
                          title="Xử lý lại"
                          aria-label="Xử lý lại"
                          onClick={() => reprocess(doc.id)}
                          className="p-2 hover:bg-amber-50 text-amber-700 rounded-lg"
                        >
                          <RotateCcw size={17} />
                        </button>
                      )}
                      <button
                        title="Sửa metadata"
                        aria-label="Sửa metadata"
                        disabled={doc.status === "processing"}
                        onClick={() => setEditing(doc)}
                        className="p-2 hover:bg-emerald-50 text-[#176b4d] rounded-lg disabled:opacity-40"
                      >
                        <Pencil size={17} />
                      </button>
                      <button
                        title="Tải file gốc"
                        aria-label="Tải file gốc"
                        onClick={() => download(doc.id)}
                        className="p-2 hover:bg-gray-100 rounded-lg"
                      >
                        <Download size={17} />
                      </button>
                      <button
                        title="Xóa"
                        aria-label="Xóa"
                        disabled={PENDING_STATUSES.includes(doc.status)}
                        onClick={() => remove(doc.id)}
                        className="p-2 hover:bg-red-50 text-red-700 rounded-lg disabled:opacity-40"
                      >
                        <Trash2 size={17} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!documents.length && (
            <p className="text-center text-[#68736c] p-12">
              Tải văn bản đầu tiên để xây legal knowledge base.
            </p>
          )}
        </div>
      </div>
      {editing && (
        <div className="fixed inset-0 z-50 bg-black/45 grid place-items-center p-4">
          <form
            onSubmit={saveMetadata}
            className="card bg-white w-full max-w-3xl max-h-[90vh] overflow-y-auto p-6"
          >
            <div className="flex justify-between">
              <div>
                <p className="text-xs font-bold text-[#176b4d]">LEGAL METADATA</p>
                <h2 className="text-2xl font-semibold mt-1">Xác minh văn bản</h2>
              </div>
              <button type="button" aria-label="Đóng" onClick={() => setEditing(null)}>
                <X />
              </button>
            </div>
            <div className="grid md:grid-cols-2 gap-4 mt-6">
              <label className="text-sm font-semibold md:col-span-2">
                Tên văn bản
                <input name="title" defaultValue={editing.title ?? ""} className="field mt-2" />
              </label>
              <label className="text-sm font-semibold">
                Số hiệu
                <input
                  name="document_number"
                  defaultValue={editing.document_number ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Loại văn bản
                <input
                  name="document_type"
                  defaultValue={editing.document_type ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold md:col-span-2">
                Cơ quan ban hành
                <input
                  name="issuing_authority"
                  defaultValue={editing.issuing_authority ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Ngày ban hành
                <input
                  name="issued_date"
                  type="date"
                  defaultValue={editing.issued_date ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Ngày hiệu lực
                <input
                  name="effective_date"
                  type="date"
                  defaultValue={editing.effective_date ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Ngày hết hiệu lực
                <input
                  name="expiry_date"
                  type="date"
                  defaultValue={editing.expiry_date ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Trạng thái
                <select
                  name="legal_status"
                  defaultValue={editing.legal_status}
                  className="field mt-2"
                >
                  {Object.entries(legalStatusLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm font-semibold">
                Lĩnh vực
                <input
                  name="practice_area"
                  defaultValue={editing.practice_area ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Mã hồ sơ/vụ việc
                <input
                  name="matter_reference"
                  defaultValue={editing.matter_reference ?? ""}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Phạm vi pháp lý
                <input
                  name="jurisdiction"
                  defaultValue={editing.jurisdiction}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Bảo mật
                <select
                  name="confidentiality"
                  defaultValue={editing.confidentiality}
                  className="field mt-2"
                >
                  {Object.entries(confidentialityLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm font-semibold md:col-span-2">
                Nguồn chính thức
                <input
                  name="source_url"
                  type="url"
                  defaultValue={editing.source_url ?? ""}
                  className="field mt-2"
                  placeholder="https://..."
                />
              </label>
            </div>
            <div className="flex justify-end gap-3 mt-6">
              <button type="button" onClick={() => setEditing(null)} className="secondary">
                Hủy
              </button>
              <button className="primary">Lưu metadata</button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
