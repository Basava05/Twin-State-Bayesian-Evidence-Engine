"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Home, Book, Search, Activity, Settings, MessageSquare, BookOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/context/AuthContext";

const NAV_ITEMS = [
  { name: "Dashboard", href: "/", icon: Home },
  { name: "Journal", href: "/journal", icon: Book },
  { name: "AI Chat", href: "/chat", icon: MessageSquare },
  { name: "Foods", href: "/food", icon: Search },
  { name: "Insights", href: "/insights", icon: Activity },
  { name: "Guide", href: "/guide", icon: BookOpen },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user } = useAuth();

  return (
    <aside className="w-64 glass border-r flex flex-col h-full sticky top-0 hidden md:flex">
      <div className="p-6">
        <h1 className="text-xl font-bold bg-gradient-to-r from-primary to-emerald-400 bg-clip-text text-transparent">
          GutDetective
        </h1>
      </div>
      <nav className="flex-1 px-4 space-y-2 mt-4">
        {NAV_ITEMS.map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-200",
                isActive
                  ? "bg-primary/20 text-primary-foreground font-medium shadow-sm"
                  : "text-muted-foreground hover:bg-white/5 hover:text-foreground"
              )}
            >
              <Icon size={18} className={cn(isActive ? "text-primary-foreground" : "text-muted-foreground")} />
              {item.name}
            </Link>
          );
        })}
        
        {user?.is_admin && (
          <div className="pt-4 mt-4 border-t border-white/10">
            <Link
              href="/admin"
              className={cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-200",
                pathname === "/admin"
                  ? "bg-rose-500/20 text-rose-400 font-medium shadow-sm border border-rose-500/30"
                  : "text-rose-400/70 hover:bg-rose-500/10 hover:text-rose-400"
              )}
            >
              <Activity size={18} className={cn(pathname === "/admin" ? "text-rose-400" : "text-rose-400/70")} />
              Admin Panel
            </Link>
          </div>
        )}
      </nav>
      <div className="p-4 border-t border-border/50">
        <Link
          href="/settings"
          className="flex items-center gap-3 px-3 py-2 rounded-lg text-muted-foreground hover:bg-white/5 hover:text-foreground transition-colors"
        >
          <Settings size={18} />
          Settings
        </Link>
      </div>
    </aside>
  );
}
