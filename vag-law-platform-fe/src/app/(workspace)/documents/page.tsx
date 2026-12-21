"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useState } from "react";
import { Download, FileText, Pencil, RefreshCw, Trash2, UploadCloud, X } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type { DocumentItem } from "@/lib/types";
import { PageHeading } from "@/components/page-heading";
import { StatusPill } from "@/components/status-pill";

const legalLabels: Record<string, string> = {
  unknown: "Chưa xác minh",
  draft: "Dự thảo",
  effective: "Còn hiệu lực",
  partially_effective: "Hiệu lực một phần",
  expired: "Hết hiệu lực",
  repealed: "Đã bãi bỏ",
};
const legalColors: Record<string, string> = {
  unknown: "bg-amber-100 text-amber-900",
  draft: "bg-slate-100 text-slate-700",
  effective: "bg-emerald-100 text-emerald-800",
  partially_effective: "bg-blue-100 text-blue-800",
  expired: "bg-orange-100 text-orange-800",
  repealed: "bg-red-100 text-red-800",
};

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
    () =>
      api<DocumentItem[]>("/documents")
        .then(setDocuments)
        .catch((error) => toast.error(error.message)),
    [],
  );

  useEffect(() => {
    load();
    const timer = setInterval(load, 8000);
    return () => clearInterval(timer);
  }, [load]);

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
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const payload = Object.fromEntries(
      Object.entries(values).map(([key, value]) => [key, value || null]),
    );
    try {
      await api<DocumentItem>(`/documents/${editing.id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      toast.success("Đã cập nhật metadata và lập chỉ mục lại văn bản.");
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
      <section className="card p-5 mb-5 grid md:grid-cols-4 gap-3 items-end">
        <label className="text-sm font-semibold">
          Trạng thái hiệu lực
          <select
            className="field mt-2"
            value={uploadMeta.legal_status}
            onChange={(e) => setUploadMeta({ ...uploadMeta, legal_status: e.target.value })}
          >
            <option value="unknown">Chưa xác minh</option>
            <option value="draft">Dự thảo</option>
            <option value="effective">Còn hiệu lực</option>
            <option value="partially_effective">Hiệu lực một phần</option>
            <option value="expired">Hết hiệu lực</option>
            <option value="repealed">Đã bãi bỏ</option>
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
          <button onClick={load} className="secondary flex items-center gap-2 text-sm">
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
                      className={`inline-flex px-2.5 py-1 rounded-full text-xs font-bold ${legalColors[doc.legal_status]}`}
                    >
                      {legalLabels[doc.legal_status]}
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
                    <p className="text-xs text-[#68736c]">{doc.confidentiality}</p>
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
                      <button
                        title="Sửa metadata"
                        onClick={() => setEditing(doc)}
                        className="p-2 hover:bg-emerald-50 text-[#176b4d] rounded-lg"
                      >
                        <Pencil size={17} />
                      </button>
                      <button
                        title="Tải file gốc"
                        onClick={() => download(doc.id)}
                        className="p-2 hover:bg-gray-100 rounded-lg"
                      >
                        <Download size={17} />
                      </button>
                      <button
                        title="Xóa"
                        onClick={() => remove(doc.id)}
                        className="p-2 hover:bg-red-50 text-red-700 rounded-lg"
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
              <button type="button" onClick={() => setEditing(null)}>
                <X />
              </button>
            </div>
            <div className="grid md:grid-cols-2 gap-4 mt-6">
              <label className="text-sm font-semibold md:col-span-2">
                Tên văn bản
                <input name="title" defaultValue={editing.title} className="field mt-2" />
              </label>
              <label className="text-sm font-semibold">
                Số hiệu
                <input
                  name="document_number"
                  defaultValue={editing.document_number}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Loại văn bản
                <input
                  name="document_type"
                  defaultValue={editing.document_type}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold md:col-span-2">
                Cơ quan ban hành
                <input
                  name="issuing_authority"
                  defaultValue={editing.issuing_authority}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Ngày ban hành
                <input
                  name="issued_date"
                  type="date"
                  defaultValue={editing.issued_date}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Ngày hiệu lực
                <input
                  name="effective_date"
                  type="date"
                  defaultValue={editing.effective_date}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Ngày hết hiệu lực
                <input
                  name="expiry_date"
                  type="date"
                  defaultValue={editing.expiry_date}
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
                  {Object.entries(legalLabels).map(([value, label]) => (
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
                  defaultValue={editing.practice_area}
                  className="field mt-2"
                />
              </label>
              <label className="text-sm font-semibold">
                Mã hồ sơ/vụ việc
                <input
                  name="matter_reference"
                  defaultValue={editing.matter_reference}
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
                  <option value="public">Công khai</option>
                  <option value="internal">Nội bộ</option>
                  <option value="confidential">Mật</option>
                  <option value="privileged">Đặc quyền luật sư–khách hàng</option>
                </select>
              </label>
              <label className="text-sm font-semibold md:col-span-2">
                Nguồn chính thức
                <input
                  name="source_url"
                  type="url"
                  defaultValue={editing.source_url}
                  className="field mt-2"
                  placeholder="https://..."
                />
              </label>
            </div>
            <div className="flex justify-end gap-3 mt-6">
              <button type="button" onClick={() => setEditing(null)} className="secondary">
                Hủy
              </button>
              <button className="primary">Lưu và lập chỉ mục lại</button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
