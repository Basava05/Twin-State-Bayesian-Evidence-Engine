"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { Users, Activity, Utensils, HeartPulse, ShieldAlert } from "lucide-react";

type AdminStats = {
  total_users: number;
  total_meals: number;
  total_symptoms: number;
  system_health: string;
};

type UserData = {
  id: string;
  email: string;
  full_name: string;
  is_admin: boolean;
  created_at: string;
};

export default function AdminDashboard() {
  const { user, token, isLoading } = useAuth();
  const router = useRouter();
  
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [users, setUsers] = useState<UserData[]>([]);
  const [loadingData, setLoadingData] = useState(true);

  useEffect(() => {
    if (isLoading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (!user.is_admin) {
      router.replace("/");
      return;
    }
    if (!token) return;

    const controller = new AbortController();
    const headers = { Authorization: `Bearer ${token}` };
    async function fetchAdminData() {
      try {
        const [statsRes, usersRes] = await Promise.all([
          fetch("/api/admin/stats", { headers, signal: controller.signal }),
          fetch("/api/admin/users", { headers, signal: controller.signal }),
        ]);
        if (statsRes.ok && usersRes.ok) {
          const [nextStats, nextUsers] = await Promise.all([statsRes.json(), usersRes.json()]);
          if (!controller.signal.aborted) {
            setStats(nextStats);
            setUsers(nextUsers);
          }
        }
      } catch (err) {
        if (!controller.signal.aborted) console.error("Failed to fetch admin data", err);
      } finally {
        if (!controller.signal.aborted) setLoadingData(false);
      }
    }
    void fetchAdminData();
    return () => controller.abort();
  }, [user, token, isLoading, router]);

  if (isLoading || loadingData) {
    return (
      <div className="flex items-center justify-center h-[80vh]">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-primary"></div>
      </div>
    );
  }

  if (!user?.is_admin) return null;

  return (
    <div className="max-w-6xl mx-auto space-y-8">
      {/* Admin Header Banner */}
      <div className="bg-gradient-to-br from-rose-950/40 via-background to-background p-8 rounded-3xl border border-rose-500/20 relative overflow-hidden shadow-[0_0_40px_-15px_rgba(244,63,94,0.3)]">
        <div className="absolute top-0 right-0 w-96 h-96 bg-rose-600/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/3" />
        <div className="absolute bottom-0 left-0 w-64 h-64 bg-orange-500/10 rounded-full blur-3xl translate-y-1/2 -translate-x-1/4" />
        
        <h1 className="text-3xl font-bold mb-2 flex items-center gap-3 text-rose-50">
          <ShieldAlert className="text-rose-500" size={32} /> 
          System Administration
        </h1>
        <p className="text-rose-200/60 max-w-xl">
          Overview of platform health, user activity, and database metrics. Access restricted to authorized personnel.
        </p>
      </div>

      {stats && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="bg-black/40 backdrop-blur-md p-6 rounded-2xl border border-white/5 relative overflow-hidden group hover:border-rose-500/30 transition-colors"
          >
            <div className="absolute top-0 right-0 w-24 h-24 bg-blue-500/10 rounded-full blur-2xl group-hover:bg-blue-500/20 transition-colors" />
            <div className="flex items-center justify-between mb-4 relative z-10">
              <h3 className="font-medium text-muted-foreground uppercase text-xs tracking-wider">Total Users</h3>
              <Users className="text-blue-400" size={20} />
            </div>
            <p className="text-4xl font-bold text-white relative z-10">{stats.total_users}</p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="bg-black/40 backdrop-blur-md p-6 rounded-2xl border border-white/5 relative overflow-hidden group hover:border-rose-500/30 transition-colors"
          >
            <div className="absolute top-0 right-0 w-24 h-24 bg-emerald-500/10 rounded-full blur-2xl group-hover:bg-emerald-500/20 transition-colors" />
            <div className="flex items-center justify-between mb-4 relative z-10">
              <h3 className="font-medium text-muted-foreground uppercase text-xs tracking-wider">Meals Logged</h3>
              <Utensils className="text-emerald-400" size={20} />
            </div>
            <p className="text-4xl font-bold text-white relative z-10">{stats.total_meals}</p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
            className="bg-black/40 backdrop-blur-md p-6 rounded-2xl border border-white/5 relative overflow-hidden group hover:border-rose-500/30 transition-colors"
          >
            <div className="absolute top-0 right-0 w-24 h-24 bg-orange-500/10 rounded-full blur-2xl group-hover:bg-orange-500/20 transition-colors" />
            <div className="flex items-center justify-between mb-4 relative z-10">
              <h3 className="font-medium text-muted-foreground uppercase text-xs tracking-wider">Symptoms Logged</h3>
              <Activity className="text-orange-400" size={20} />
            </div>
            <p className="text-4xl font-bold text-white relative z-10">{stats.total_symptoms}</p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4 }}
            className="bg-black/40 backdrop-blur-md p-6 rounded-2xl border border-white/5 relative overflow-hidden group hover:border-rose-500/30 transition-colors"
          >
            <div className="absolute top-0 right-0 w-24 h-24 bg-rose-500/10 rounded-full blur-2xl group-hover:bg-rose-500/20 transition-colors" />
            <div className="flex items-center justify-between mb-4 relative z-10">
              <h3 className="font-medium text-muted-foreground uppercase text-xs tracking-wider">System Health</h3>
              <HeartPulse className="text-rose-400" size={20} />
            </div>
            <p className="text-3xl font-bold text-transparent bg-clip-text bg-gradient-to-r from-rose-400 to-orange-400 relative z-10">
              {stats.system_health}
            </p>
          </motion.div>
        </div>
      )}

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.5 }}
        className="bg-black/40 backdrop-blur-md rounded-2xl border border-white/5 overflow-hidden shadow-xl"
      >
        <div className="p-6 border-b border-white/5 bg-gradient-to-r from-white/5 to-transparent flex items-center justify-between">
          <h2 className="text-lg font-bold text-white">User Directory</h2>
          <div className="text-xs text-muted-foreground bg-black/50 px-3 py-1.5 rounded-full border border-white/10">
            {users.length} Total Records
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="bg-black/20 text-xs uppercase tracking-wider text-muted-foreground/80">
              <tr>
                <th className="px-6 py-4 font-medium border-b border-white/5">Name</th>
                <th className="px-6 py-4 font-medium border-b border-white/5">Email</th>
                <th className="px-6 py-4 font-medium border-b border-white/5">Role</th>
                <th className="px-6 py-4 font-medium border-b border-white/5">Joined</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-white/5 transition-colors group">
                  <td className="px-6 py-4">
                    <div className="font-medium text-white/90 group-hover:text-white transition-colors">{u.full_name}</div>
                  </td>
                  <td className="px-6 py-4 text-muted-foreground text-sm">{u.email}</td>
                  <td className="px-6 py-4">
                    {u.is_admin ? (
                      <span className="px-2.5 py-1 text-xs font-semibold bg-rose-500/20 text-rose-400 border border-rose-500/20 rounded-md">Admin</span>
                    ) : (
                      <span className="px-2.5 py-1 text-xs font-semibold bg-white/5 text-muted-foreground border border-white/10 rounded-md">User</span>
                    )}
                  </td>
                  <td className="px-6 py-4 text-muted-foreground text-sm font-mono">
                    {new Date(u.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </motion.div>
    </div>
  );
}
