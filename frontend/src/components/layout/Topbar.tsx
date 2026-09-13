"use client";

import { Bell, User, Menu, X, Home, Book, Search, Activity, Settings, MessageSquare, BookOpen } from "lucide-react";
import { usePathname } from "next/navigation";
import Link from "next/link";
import { useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { name: "Dashboard", href: "/", icon: Home },
  { name: "Journal", href: "/journal", icon: Book },
  { name: "AI Chat", href: "/chat", icon: MessageSquare },
  { name: "Foods", href: "/food", icon: Search },
  { name: "Insights", href: "/insights", icon: Activity },
  { name: "Guide", href: "/guide", icon: BookOpen },
];

export function Topbar() {
  const pathname = usePathname();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  
  const getPageTitle = () => {
    if (pathname === "/") return "Dashboard";
    const path = pathname.split('/')[1];
    return path ? path.charAt(0).toUpperCase() + path.slice(1) : "Dashboard";
  };

  const { user, logout } = useAuth();

  return (
    <>
      <header className="h-16 glass border-b flex items-center justify-between px-4 md:px-8 sticky top-0 z-20">
        <div className="flex items-center gap-3">
          <button 
            className="md:hidden p-2 text-muted-foreground hover:text-foreground hover:bg-white/5 rounded-full transition-colors"
            onClick={() => setIsMobileMenuOpen(true)}
          >
            <Menu size={20} />
          </button>
          <h2 className="text-xl font-semibold tracking-tight">{getPageTitle()}</h2>
        </div>
        <div className="flex items-center gap-2 md:gap-4">
          {user ? (
            <>
              <button className="p-2 text-muted-foreground hover:text-foreground hover:bg-white/5 rounded-full transition-colors hidden sm:block">
                <Bell size={20} />
              </button>
              <div className="relative group">
                <div className="w-8 h-8 rounded-full bg-primary/20 flex items-center justify-center text-primary-foreground border border-primary/50 cursor-pointer">
                  <User size={16} />
                </div>
                <div className="absolute right-0 mt-2 w-48 bg-background border border-white/10 rounded-xl shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all">
                  <div className="p-3 border-b border-white/10">
                    <p className="text-sm font-medium">{user.full_name}</p>
                    <p className="text-xs text-muted-foreground truncate">{user.email}</p>
                  </div>
                  <div className="p-2">
                    <button 
                      onClick={logout}
                      className="w-full text-left px-3 py-2 text-sm text-rose-400 hover:bg-white/5 rounded-lg transition-colors"
                    >
                      Logout
                    </button>
                  </div>
                </div>
              </div>
            </>
          ) : (
            <div className="flex items-center gap-3">
              <Link href="/login" className="text-sm font-medium hover:text-primary transition-colors hidden sm:block">Login</Link>
              <Link href="/signup" className="text-sm font-medium bg-primary hover:bg-primary/90 text-white px-3 py-1.5 md:px-4 md:py-2 rounded-xl transition-colors">Sign Up</Link>
            </div>
          )}
        </div>
      </header>

      {/* Mobile Menu Overlay */}
      {isMobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex">
          <div 
            className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setIsMobileMenuOpen(false)}
          />
          <div className="w-64 max-w-xs h-full bg-background border-r border-border/50 relative z-10 flex flex-col shadow-2xl animate-in slide-in-from-left duration-200">
            <div className="p-4 flex items-center justify-between border-b border-border/50">
              <h1 className="text-xl font-bold bg-gradient-to-r from-primary to-emerald-400 bg-clip-text text-transparent">
                GutDetective
              </h1>
              <button 
                onClick={() => setIsMobileMenuOpen(false)}
                className="p-2 text-muted-foreground hover:text-foreground rounded-full"
              >
                <X size={20} />
              </button>
            </div>
            
            <nav className="flex-1 overflow-y-auto p-4 space-y-2">
              {NAV_ITEMS.map((item) => {
                const isActive = pathname === item.href;
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setIsMobileMenuOpen(false)}
                    className={cn(
                      "flex items-center gap-3 px-3 py-3 rounded-lg transition-all duration-200",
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
                    onClick={() => setIsMobileMenuOpen(false)}
                    className={cn(
                      "flex items-center gap-3 px-3 py-3 rounded-lg transition-all duration-200",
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
                onClick={() => setIsMobileMenuOpen(false)}
                className="flex items-center gap-3 px-3 py-3 rounded-lg text-muted-foreground hover:bg-white/5 hover:text-foreground transition-colors"
              >
                <Settings size={18} />
                Settings
              </Link>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
