"use client";

import { useState, useEffect } from "react";
import { useAuth } from "@/context/AuthContext";
import type { Dashboard } from "@/lib/dashboard";

const API_URL = "/api";

export default function Home() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [loading, setLoading] = useState(true);

  const { token, isLoading } = useAuth();

  useEffect(() => {
    const controller = new AbortController();
    async function fetchDashboard() {
      if (!token) return;
      try {
        const res = await fetch(`${API_URL}/insights/dashboard`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (res.ok) {
          const json = await res.json();
          setData(json);
        }
      } catch (e) {
        if (!controller.signal.aborted) console.error("Failed to load dashboard data:", e);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void fetchDashboard();
    return () => controller.abort();
  }, [token]);

  const mealsCount = data?.today?.meals_count ?? "--";
  
  let cautionIngredient = "None";
  if (data?.insights?.caution_ingredients && data.insights.caution_ingredients.length > 0) {
    cautionIngredient = data.insights.caution_ingredients[0].ingredient_name;
  }

  return (
    <div className="space-y-6">
      <div className="glass p-6 rounded-2xl flex flex-col gap-4">
        <h1 className="text-2xl font-bold">Welcome back!</h1>
        <p className="text-muted-foreground">
          Your gut health overview is looking great today. Let&apos;s see what the AI has to say.
        </p>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="glass p-6 rounded-2xl h-48 flex flex-col justify-center items-center">
          {(isLoading || (token && loading)) ? (
            <span className="text-muted-foreground text-sm">Loading...</span>
          ) : (
            <>
              <span className="text-4xl font-bold text-primary">{data?.insights?.total_logged_days || 0}</span>
              <span className="text-sm text-muted-foreground mt-2">Days Tracked</span>
            </>
          )}
        </div>
        <div className="glass p-6 rounded-2xl h-48 flex flex-col justify-center items-center">
          {(isLoading || (token && loading)) ? (
            <span className="text-muted-foreground text-sm">Loading...</span>
          ) : (
            <>
              <span className="text-4xl font-bold text-emerald-400">{mealsCount}</span>
              <span className="text-sm text-muted-foreground mt-2">Meals Logged Today</span>
            </>
          )}
        </div>
        <div className="glass p-6 rounded-2xl h-48 flex flex-col justify-center items-center text-center px-4">
          {(isLoading || (token && loading)) ? (
            <span className="text-muted-foreground text-sm">Loading...</span>
          ) : (
            <>
              <span className={`text-xl font-medium capitalize ${cautionIngredient === "None" ? "text-muted-foreground" : "text-red-400"}`}>
                {cautionIngredient}
              </span>
              <span className="text-sm text-muted-foreground mt-2">Caution Ingredient</span>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
