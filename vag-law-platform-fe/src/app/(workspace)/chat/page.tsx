"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  ExternalLink,
  History,
  LoaderCircle,
  MessageSquareText,
  Send,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { legalStatusLabel, localIsoDate } from "@/lib/labels";
import type { DocumentItem, QueryHistoryItem, QueryResponse } from "@/lib/types";
import { PageHeading } from "@/components/page-heading";

export default function ChatPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<QueryHistoryItem[]>([]);
  const [asOfDate, setAsOfDate] = useState(() => localIsoDate());
  const [requireEffective, setRequireEffective] = useState(true);
  const [includeUnknown, setIncludeUnknown] = useState(true);
  const [matterReference, setMatterReference] = useState("");
  useEffect(() => {
    api<DocumentItem[]>("/documents?status=ready&limit=500")
      .then(setDocuments)
      .catch(() => {});
  }, []);
  const loadHistory = useCallback(
    () =>
      api<QueryHistoryItem[]>("/queries/history")
        .then((items) => setHistory(items.slice(0, 10)))
        .catch(() => {}),
    [],
  );
  useEffect(() => {
    loadHistory();
  }, [loadHistory]);
  function toggle(id: string) {
    setSelected((values) =>
      values.includes(id) ? values.filter((x) => x !== id) : [...values, id],
    );
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const question = String(form.get("question"));
    setLoading(true);
    setResult(null);
    try {
      setResult(
        await api<QueryResponse>("/queries", {
          method: "POST",
          body: JSON.stringify({
            question,
            document_ids: selected,
            as_of_date: asOfDate,
            require_effective: requireEffective,
            include_unknown_status: includeUnknown,
            matter_reference: matterReference || null,
          }),
        }),
      );
      loadHistory();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Không thể truy vấn");
    } finally {
      setLoading(false);
    }
  }
  return (
    <>
      <PageHeading
        eyebrow="Legal research VAG"
        title="Tra cứu và phân tích pháp lý"
        description="Kết hợp semantic retrieval với số hiệu, Điều/Khoản/Điểm, mốc hiệu lực và ảnh trang gốc. Kết quả là tài liệu hỗ trợ nghiên cứu, không phải ý kiến pháp lý cuối cùng."
      />
      <div className="grid xl:grid-cols-[340px_1fr] gap-5">
        <aside className="card p-5 h-fit">
          <h2 className="font-semibold">Phạm vi nghiên cứu</h2>
          <label className="block text-xs font-semibold mt-4">
            Đánh giá tại ngày
            <input
              type="date"
              className="field mt-2"
              value={asOfDate}
              onChange={(e) => setAsOfDate(e.target.value)}
            />
          </label>
          <label className="block text-xs font-semibold mt-3">
            Mã hồ sơ/vụ việc
            <input
              className="field mt-2"
              value={matterReference}
              onChange={(e) => setMatterReference(e.target.value)}
              placeholder="Bỏ trống để tìm toàn kho"
            />
          </label>
          <label className="flex gap-2 mt-4 text-xs">
            <input
              type="checkbox"
              checked={requireEffective}
              onChange={(e) => setRequireEffective(e.target.checked)}
              className="accent-[#176b4d]"
            />{" "}
            Chỉ dùng văn bản phù hợp hiệu lực
          </label>
          <label className="flex gap-2 mt-2 text-xs">
            <input
              type="checkbox"
              checked={includeUnknown}
              onChange={(e) => setIncludeUnknown(e.target.checked)}
              className="accent-[#176b4d]"
            />{" "}
            Cho phép văn bản chưa xác minh hiệu lực
          </label>
          <p className="text-xs text-[#5f6a63] mt-5">Chọn văn bản cụ thể nếu cần thu hẹp thêm.</p>
          <div className="mt-3 max-h-72 overflow-y-auto space-y-2">
            {documents.map((doc) => (
              <label
                key={doc.id}
                className="flex gap-3 p-3 rounded-xl border border-[#e0e3dd] cursor-pointer hover:bg-[#f5f7f3]"
              >
                <input
                  type="checkbox"
                  checked={selected.includes(doc.id)}
                  onChange={() => toggle(doc.id)}
                  className="accent-[#176b4d]"
                />
                <span className="text-sm font-medium break-all">
                  {doc.document_number || doc.filename}
                  <small className="block text-[#5f6a63] mt-1">
                    {legalStatusLabel(doc.legal_status)} · {doc.page_count} trang
                  </small>
                </span>
              </label>
            ))}
            {!documents.length && (
              <p className="text-sm text-[#5f6a63] py-6">Chưa có văn bản sẵn sàng.</p>
            )}
          </div>
        </aside>
        <section className="space-y-5">
          <form onSubmit={submit} className="card p-5">
            <label className="font-semibold flex items-center gap-2">
              <MessageSquareText size={19} className="text-[#176b4d]" /> Câu hỏi
            </label>
            <textarea
              name="question"
              required
              minLength={3}
              rows={4}
              className="field mt-3 resize-y"
              placeholder="Ví dụ: Cơ quan nào có thẩm quyền thực hiện nội dung này và căn cứ ở trang nào?"
            />
            <div className="flex justify-between items-center mt-3">
              <p className="text-xs text-[#5f6a63]">
                {selected.length
                  ? `${selected.length} tài liệu được chọn`
                  : "Toàn bộ knowledge base"}
              </p>
              <button
                disabled={loading || !documents.length}
                className="primary flex gap-2 items-center"
              >
                {loading ? <LoaderCircle className="animate-spin" size={18} /> : <Send size={18} />}{" "}
                {loading ? "Đang đối chiếu..." : "Truy vấn"}
              </button>
            </div>
          </form>
          {loading && (
            <div className="card p-8 flex gap-4 items-center">
              <div className="h-12 w-12 bg-[#e4eddf] rounded-xl grid place-items-center">
                <Sparkles className="text-[#176b4d] animate-pulse" />
              </div>
              <div>
                <p className="font-semibold">Đang kiểm chứng căn cứ với ảnh trang gốc</p>
                <p className="text-sm text-[#5f6a63]">
                  Legal scope → hybrid rerank → OpenAI Vision grounding
                </p>
              </div>
            </div>
          )}
          {result && (
            <article className="card p-6 md:p-8">
              <div className="flex justify-between gap-4">
                <div>
                  <h2 className="text-xl font-semibold">Kết quả nghiên cứu</h2>
                  <p className="text-xs text-[#5f6a63] mt-1">Mốc đánh giá: {result.as_of_date}</p>
                </div>
                <span className="text-xs text-[#5f6a63]">{result.latency_ms} ms</span>
              </div>
              <p className="mt-5 whitespace-pre-wrap leading-7">{result.answer}</p>
              {result.legal_basis.length > 0 && (
                <div className="mt-6 border-l-4 border-[#176b4d] bg-[#f2f6ee] p-5">
                  <h3 className="font-semibold">Căn cứ pháp lý</h3>
                  <ol className="mt-3 space-y-2 list-decimal pl-5 text-sm">
                    {result.legal_basis.map((basis, i) => (
                      <li key={i}>{basis}</li>
                    ))}
                  </ol>
                </div>
              )}
              {result.key_points.length > 0 && (
                <div className="mt-6 bg-[#f5f5f2] rounded-xl p-5">
                  <h3 className="font-semibold">Nhận định chính</h3>
                  <ul className="mt-3 space-y-2 list-disc pl-5 text-sm">
                    {result.key_points.map((point, i) => (
                      <li key={i}>{point}</li>
                    ))}
                  </ul>
                </div>
              )}
              <h3 className="font-semibold mt-7">Nguồn kiểm chứng</h3>
              <div className="grid md:grid-cols-2 gap-3 mt-3">
                {result.sources.map((source, i) => (
                  <a
                    key={`${source.document_id}-${source.page_number}-${i}`}
                    href={source.image_url ?? undefined}
                    target="_blank"
                    rel="noreferrer"
                    className="border border-[#dfe3dc] rounded-xl p-4 hover:border-[#176b4d]"
                  >
                    <div className="flex justify-between gap-3">
                      <span className="font-semibold text-sm">{source.citation}</span>
                      <ExternalLink size={15} className="shrink-0" />
                    </div>
                    <p className="text-xs text-[#5f6a63] mt-2">
                      {legalStatusLabel(source.legal_status)} · độ tương đồng{" "}
                      {((source.semantic_score ?? source.score) * 100).toFixed(1)}%
                    </p>
                  </a>
                ))}
              </div>
              {result.uncertainties.length > 0 && (
                <div className="mt-6 border-l-4 border-amber-400 bg-amber-50 p-4">
                  <p className="font-semibold text-amber-900">Điểm cần chuyên viên xác minh</p>
                  {result.uncertainties.map((item, i) => (
                    <p key={i} className="text-sm text-amber-900 mt-1">
                      • {item}
                    </p>
                  ))}
                </div>
              )}
              <p className="mt-6 text-xs text-[#5f6a63] border-t pt-4">{result.disclaimer}</p>
            </article>
          )}
          {history.length > 0 && (
            <section className="card p-5 md:p-6">
              <h2 className="font-semibold flex items-center gap-2">
                <History size={18} className="text-[#176b4d]" /> Lịch sử nghiên cứu gần đây
              </h2>
              <div className="mt-4 divide-y divide-[#e5e7e2]">
                {history.map((item) => (
                  <details key={item.id} className="py-3 group">
                    <summary className="cursor-pointer list-none flex justify-between gap-4">
                      <span className="font-medium group-open:text-[#176b4d]">{item.question}</span>
                      <span className="text-xs text-[#5f6a63] shrink-0">
                        {new Date(item.created_at).toLocaleString("vi-VN")}
                      </span>
                    </summary>
                    <p className="mt-3 text-sm whitespace-pre-wrap leading-6">{item.answer}</p>
                    {item.legal_basis.length > 0 && (
                      <ol className="mt-3 space-y-1 text-sm list-decimal pl-5">
                        {item.legal_basis.map((basis, i) => (
                          <li key={`${item.id}-basis-${i}`}>{basis}</li>
                        ))}
                      </ol>
                    )}
                    {item.sources.length > 0 && (
                      <ul className="mt-3 space-y-1 text-xs text-[#5f6a63] list-disc pl-5">
                        {item.sources.map((source, i) => (
                          <li key={`${item.id}-${i}`}>{source.citation}</li>
                        ))}
                      </ul>
                    )}
                  </details>
                ))}
              </div>
            </section>
          )}
        </section>
      </div>
    </>
  );
}
