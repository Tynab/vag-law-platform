"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  Files,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  ScanSearch,
  X,
} from "lucide-react";
import clsx from "clsx";
import { Dialog } from "@/components/dialog";
import { currentUser, logout as endSession } from "@/lib/api";
import type { User } from "@/lib/types";

const navigation = [
  { href: "/dashboard", label: "Tổng quan", icon: LayoutDashboard },
  { href: "/documents", label: "Kho văn bản", icon: Files },
  { href: "/chat", label: "Nghiên cứu pháp lý", icon: MessageSquareText },
  { href: "/activity", label: "Nhật ký", icon: Activity },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    currentUser().then((me) => (me ? setUser(me) : router.replace("/login")));
  }, [router]);
  async function logout() {
    try {
      await endSession();
    } finally {
      router.replace("/login");
    }
  }
  const sidebar = (
    <>
      <div className="h-20 px-6 flex items-center gap-3 border-b border-white/10">
        <span className="h-10 w-10 rounded-xl bg-[#dff2b0] text-[#123c2e] grid place-items-center">
          <ScanSearch size={22} />
        </span>
        <div>
          <p className="font-bold leading-tight">Legal VAG</p>
          <p className="text-[11px] text-white/45">Evidence-grounded research</p>
        </div>
      </div>
      <nav className="p-4 space-y-1 flex-1">
        {navigation.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            onClick={() => setOpen(false)}
            className={clsx(
              "flex items-center gap-3 px-4 py-3 rounded-xl text-sm transition",
              path === href || path.startsWith(`${href}/`)
                ? "bg-white/12 text-white"
                : "text-white/60 hover:text-white hover:bg-white/5",
            )}
          >
            <Icon size={19} />
            {label}
          </Link>
        ))}
      </nav>
      <div className="p-4 border-t border-white/10">
        <div className="px-3 mb-3">
          <p className="text-sm font-semibold truncate">{user?.full_name ?? "Đang tải..."}</p>
          <p className="text-xs text-white/45 truncate">{user?.email}</p>
        </div>
        <button
          onClick={logout}
          className="w-full flex items-center gap-3 px-3 py-2 text-sm text-white/60 hover:text-white"
        >
          <LogOut size={18} /> Đăng xuất
        </button>
      </div>
    </>
  );
  return (
    <div className="min-h-screen">
      <aside className="hidden lg:flex fixed inset-y-0 left-0 w-64 bg-[#123c2e] text-white flex-col">
        {sidebar}
      </aside>
      {open && (
        <Dialog
          labelledBy="mobile-menu-title"
          onClose={() => setOpen(false)}
          backdropClassName="fixed inset-0 z-40 lg:hidden bg-black/40"
          className="relative h-full w-72 bg-[#123c2e] text-white flex flex-col"
        >
          <span id="mobile-menu-title" className="sr-only">
            Menu điều hướng
          </span>
          <button
            aria-label="Đóng menu"
            onClick={() => setOpen(false)}
            className="absolute top-6 right-5 text-white/70 hover:text-white"
          >
            <X size={20} />
          </button>
          {sidebar}
        </Dialog>
      )}
      <header className="lg:hidden h-16 px-5 flex items-center justify-between border-b bg-white">
        <button aria-label="Mở menu" aria-expanded={open} onClick={() => setOpen(true)}>
          <Menu />
        </button>
        <span className="font-bold">Legal VAG</span>
        <span className="w-6" aria-hidden />
      </header>
      <main className="lg:ml-64 min-h-screen p-5 md:p-8 lg:p-10">
        {/* Pages load their data on mount, so wait for the session check first. */}
        {user ? (
          children
        ) : (
          <p className="text-sm text-[#5f6a63]" role="status">
            Đang tải...
          </p>
        )}
      </main>
    </div>
  );
}
