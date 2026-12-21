"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { ScanSearch } from "lucide-react";
import { toast } from "sonner";
import { currentUser, login } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    currentUser().then((user) => user && router.replace("/dashboard"));
  }, [router]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    const form = new FormData(event.currentTarget);
    try {
      await login(String(form.get("email")), String(form.get("password")));
      router.replace("/dashboard");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Không thể đăng nhập");
    } finally {
      setLoading(false);
    }
  }
  return (
    <main className="min-h-screen grid lg:grid-cols-2">
      <section className="hidden lg:flex bg-[#123c2e] text-white p-14 flex-col justify-between relative overflow-hidden">
        <div className="absolute h-96 w-96 rounded-full bg-[#dff2b0]/10 -right-20 top-24" />
        <div className="flex items-center gap-3 text-lg font-bold">
          <ScanSearch className="text-[#dff2b0]" /> Legal VAG
        </div>
        <div className="relative max-w-xl">
          <p className="text-[#dff2b0] uppercase tracking-[.2em] text-xs font-bold">
            Legal Visual Augmented Generation
          </p>
          <h1 className="text-5xl leading-tight font-semibold mt-4">
            Nghiên cứu pháp lý với căn cứ có thể kiểm chứng.
          </h1>
          <p className="text-white/65 mt-6 text-lg">
            Tra cứu số hiệu, Điều/Khoản/Điểm và đối chiếu trực tiếp ảnh trang gốc bằng OpenAI
            Vision.
          </p>
        </div>
        <p className="text-white/45 text-sm">Private workspace · Source-grounded answers</p>
      </section>
      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-md">
          <p className="text-sm font-bold text-[#176b4d]">CHÀO MỪNG TRỞ LẠI</p>
          <h2 className="text-3xl font-semibold mt-2">Đăng nhập workspace</h2>
          <p className="text-[#5f6a63] mt-2">Quản lý và truy vấn kho tri thức trực quan.</p>
          <form onSubmit={submit} className="mt-8 space-y-4">
            <label className="block text-sm font-semibold">
              Email
              <input
                name="email"
                type="email"
                required
                className="field mt-2"
                placeholder="you@company.vn"
              />
            </label>
            <label className="block text-sm font-semibold">
              Mật khẩu
              <input
                name="password"
                type="password"
                required
                className="field mt-2"
                placeholder="Tối thiểu 8 ký tự"
              />
            </label>
            <button disabled={loading} className="primary w-full mt-2">
              {loading ? "Đang đăng nhập..." : "Đăng nhập"}
            </button>
          </form>
          <p className="text-sm text-[#5f6a63] mt-6 text-center">
            Chưa có tài khoản?{" "}
            <Link href="/register" className="font-bold text-[#176b4d]">
              Tạo tài khoản
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
