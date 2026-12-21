"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { toast } from "sonner";
import { api, authStore } from "@/lib/api";
import type { AuthResponse } from "@/lib/types";

export default function RegisterPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    const form = new FormData(event.currentTarget);
    try {
      const result = await api<AuthResponse>("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: form.get("name"),
          email: form.get("email"),
          password: form.get("password"),
        }),
      });
      authStore.set(result.access_token);
      router.replace("/dashboard");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Không thể đăng ký");
    } finally {
      setLoading(false);
    }
  }
  return (
    <main className="min-h-screen flex items-center justify-center p-6 bg-[radial-gradient(circle_at_top_left,#e6f0dc,transparent_42%)]">
      <div className="card w-full max-w-lg p-8 md:p-10">
        <p className="text-sm font-bold text-[#176b4d]">LEGAL VAG</p>
        <h1 className="text-3xl font-semibold mt-2">Tạo legal workspace</h1>
        <p className="text-[#68736c] mt-2">
          Văn bản, hồ sơ và vectors được tách biệt theo từng tài khoản.
        </p>
        <form onSubmit={submit} className="mt-8 space-y-4">
          <label className="block text-sm font-semibold">
            Họ và tên
            <input name="name" required minLength={2} className="field mt-2" />
          </label>
          <label className="block text-sm font-semibold">
            Email
            <input name="email" type="email" required className="field mt-2" />
          </label>
          <label className="block text-sm font-semibold">
            Mật khẩu
            <input name="password" type="password" required minLength={8} className="field mt-2" />
          </label>
          <button disabled={loading} className="primary w-full">
            {loading ? "Đang tạo..." : "Tạo tài khoản"}
          </button>
        </form>
        <p className="text-sm text-center text-[#68736c] mt-6">
          Đã có tài khoản?{" "}
          <Link href="/login" className="font-bold text-[#176b4d]">
            Đăng nhập
          </Link>
        </p>
      </div>
    </main>
  );
}
