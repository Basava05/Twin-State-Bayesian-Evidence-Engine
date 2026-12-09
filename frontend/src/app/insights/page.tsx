"use client";

import { Activity, AlertTriangle, CheckCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import type { Dashboard } from "@/lib/dashboard";

const API_URL = "/api";

export default function InsightsPage() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [loading, setLoading] = useState(true);

  const { token, isLoading } = useAuth();

  useEffect(() => {
    const controller = new AbortController();
    async function fetchData() {
      if (!token) return;
      try {
        const res = await fetch(`${API_URL}/insights/dashboard`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (res.ok) setData(await res.json());
      } catch (err) {
        if (!controller.signal.aborted) console.error(err);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void fetchData();
    return () => controller.abort();
  }, [token]);

  if (isLoading || (token && loading)) {
    return <div className="p-8 text-center text-muted-foreground">Loading insights...</div>;
  }

  const { today, insights } = data || { today: {}, insights: {} };
  const mealsCount = today?.meals_count ?? 0;
  const symptomsCount = today?.symptoms_count ?? 0;
  const topOffenders = insights?.caution_ingredients || [];
  const safeIngredients = insights?.safe_ingredients || [];
  const insufficientData = insights?.insufficient_data || [];

  return (
    <div className="space-y-8 h-full overflow-y-auto">
      <div className="glass p-8 rounded-2xl border border-white/10">
        <h1 className="text-3xl font-bold mb-2">Gut Health Insights</h1>
        <p className="text-muted-foreground">
          Based on your logged history. The meal and symptom cards show the last 24 hours.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
        <div className="glass p-6 rounded-2xl border border-white/10 bg-primary/5">
          <div className="flex justify-between items-start mb-4">
            <h3 className="text-sm font-medium text-primary">Evidence Count</h3>
            <Activity className="text-primary" size={20} />
          </div>
          <div className="text-4xl font-bold text-primary">{insights?.total_evidence_records ?? 0}</div>
          <p className="text-xs text-primary/70 mt-2">Ingredients tracked</p>
        </div>

        <div className="glass p-6 rounded-2xl border border-white/10">
          <div className="flex justify-between items-start mb-4">
            <h3 className="text-sm font-medium text-muted-foreground">Meals Logged</h3>
            <CheckCircle className="text-emerald-400" size={20} />
          </div>
          <div className="text-4xl font-bold">{mealsCount}</div>
          <p className="text-xs text-muted-foreground mt-2">Last 24 hours</p>
        </div>

        <div className="glass p-6 rounded-2xl border border-white/10">
          <div className="flex justify-between items-start mb-4">
            <h3 className="text-sm font-medium text-muted-foreground">Symptoms Logged</h3>
            <AlertTriangle className="text-rose-400" size={20} />
          </div>
          <div className="text-4xl font-bold">{symptomsCount}</div>
          <p className="text-xs text-muted-foreground mt-2">Last 24 hours</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="glass p-6 rounded-2xl border border-white/10">
          <h2 className="text-xl font-bold mb-6">Ingredients to Watch</h2>
          <div className="space-y-4">
            {topOffenders.length === 0 ? (
              <div className="text-sm text-muted-foreground">No elevated ingredient associations to show.</div>
            ) : (
              topOffenders.map((item, idx: number) => (
                <div key={idx} className="flex items-center justify-between p-4 bg-black/20 rounded-xl">
                  <span className="font-medium">{item.ingredient_name}</span>
                  <span className="text-rose-400 text-sm font-bold">{Math.round(item.reaction_rate * 100)}% estimated association</span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="glass p-6 rounded-2xl border border-white/10">
          <h2 className="text-xl font-bold mb-6">Safe Ingredients</h2>
          <div className="space-y-4">
            {safeIngredients.length === 0 ? (
              <div className="text-sm text-muted-foreground">Not enough safe ingredients verified yet.</div>
            ) : (
              safeIngredients.map((item, idx: number) => (
                <div key={idx} className="flex items-center justify-between p-4 bg-black/20 rounded-xl">
                  <span className="font-medium">{item.ingredient_name}</span>
                  <span className="text-emerald-400 text-sm font-bold">Verified Safe</span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="glass p-6 rounded-2xl border border-white/10">
          <h2 className="text-xl font-bold mb-6">Needs More Tracking</h2>
          <div className="space-y-4">
            {insufficientData.length === 0 ? (
              <div className="text-sm text-muted-foreground">No ingredients missing data currently.</div>
            ) : (
              insufficientData.map((item, idx: number) => (
                <div key={idx} className="flex items-center justify-between p-4 bg-black/20 rounded-xl">
                  <span className="font-medium">{item.ingredient_name}</span>
                  <span className="text-yellow-400/80 text-sm font-bold">Insufficient Data</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
