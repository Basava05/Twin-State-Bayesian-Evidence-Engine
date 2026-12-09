"use client";

import { useState, useEffect, useCallback } from "react";
import { Search, Plus, Calendar, Activity, Utensils, Trash2, Edit2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/context/AuthContext";
import { useRouter } from "next/navigation";
import type { Dashboard, DashboardMeal, DashboardSymptom } from "@/lib/dashboard";

type TimelineEvent =
  | (DashboardMeal & { type: "meal"; time: Date })
  | (DashboardSymptom & { type: "symptom"; time: Date });

type QuickLogs = {
  sleep: { hours_slept: number; quality_score: number };
  stress: { stress_level: number };
  water: { glasses_consumed: number };
  exercise: { type: string; duration_minutes: number };
};

export default function JournalPage() {
  const { user, token, isLoading } = useAuth();
  const router = useRouter();

  const [activeTab, setActiveTab] = useState<"meal" | "symptom" | "sleep" | "stress" | "water" | "exercise">("meal");
  const [mealName, setMealName] = useState("");
  const [mealHour, setMealHour] = useState("12");
  const [mealMinute, setMealMinute] = useState("00");
  const [mealAmPm, setMealAmPm] = useState("PM");
  const [symptomType, setSymptomType] = useState("");
  const [symptomSeverity, setSymptomSeverity] = useState(5);
  const [symptomHour, setSymptomHour] = useState("12");
  const [symptomMinute, setSymptomMinute] = useState("00");
  const [symptomAmPm, setSymptomAmPm] = useState("PM");
  
  // Memory Module State
  const [sleepHours, setSleepHours] = useState(8);
  const [sleepQuality, setSleepQuality] = useState(5);
  const [stressLevel, setStressLevel] = useState(5);
  const [waterGlasses, setWaterGlasses] = useState(1);
  const [exerciseType, setExerciseType] = useState("cardio");
  const [exerciseMinutes, setExerciseMinutes] = useState(30);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [timelineEvents, setTimelineEvents] = useState<TimelineEvent[]>([]);
  const [loadingTimeline, setLoadingTimeline] = useState(true);

  // Edit State
  const [editingEventId, setEditingEventId] = useState<string | null>(null);
  const editingTime = timelineEvents.find((event) => event.id === editingEventId)?.time;

  const fetchTimeline = useCallback(async (signal?: AbortSignal) => {
    if (!token) return;
    try {
      const res = await fetch("/api/insights/dashboard", {
        headers: { Authorization: `Bearer ${token}` },
        signal,
      });
      if (!res.ok) return;
      const data: Dashboard = await res.json();
      
      const meals = (data.today?.meals || []).map((m) => {
        const timeStr = m.logged_at.endsWith("Z") || m.logged_at.includes("+") ? m.logged_at : m.logged_at + "Z";
        return { ...m, type: "meal" as const, time: new Date(timeStr) };
      });
      const symptoms = (data.today?.symptoms || []).map((s) => {
        const timeStr = s.logged_at.endsWith("Z") || s.logged_at.includes("+") ? s.logged_at : s.logged_at + "Z";
        return { ...s, type: "symptom" as const, time: new Date(timeStr) };
      });
      
      const allEvents = [...meals, ...symptoms].sort((a, b) => b.time.getTime() - a.time.getTime());
      if (!signal?.aborted) setTimelineEvents(allEvents);
    } catch (err) {
      if (!signal?.aborted) console.error("Failed to fetch timeline", err);
    } finally {
      if (!signal?.aborted) setLoadingTimeline(false);
    }
  }, [token]);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.resolve().then(() => {
      if (!controller.signal.aborted) return fetchTimeline(controller.signal);
    });
    return () => controller.abort();
  }, [fetchTimeline]);

  const handleLogMeal = async () => {
    if (!user) {
      router.push("/login");
      return;
    }
    if (!mealName) return alert("Please enter a food name");
    setIsSubmitting(true);
    
    try {
      const today = editingTime ? new Date(editingTime) : new Date();
      let hours = parseInt(mealHour, 10);
      if (mealAmPm === "PM" && hours !== 12) hours += 12;
      if (mealAmPm === "AM" && hours === 12) hours = 0;
      if (!editingTime || hours !== today.getHours() || Number(mealMinute) !== today.getMinutes()) {
        today.setHours(hours, Number(mealMinute), 0, 0);
      }

      const url = editingEventId 
        ? `/api/journal/meals/${editingEventId}`
        : "/api/journal/meal";
        
      const method = editingEventId ? "PUT" : "POST";

      const res = await fetch(url, {
        method,
        headers: { 
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          food_name: mealName,
          meal_type: "lunch",
          logged_at: today.toISOString(),
          source: "manual"
        })
      });
      
      if (!res.ok) throw new Error("Failed to log meal");
      setMealName("");
      setEditingEventId(null);
      fetchTimeline();
    } catch (err) {
      alert("Error logging meal");
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleLogSymptom = async () => {
    if (!user) {
      router.push("/login");
      return;
    }
    if (!symptomType) return alert("Please select a symptom");
    setIsSubmitting(true);
    
    try {
      const scaledSeverity = Math.max(1, Math.ceil(symptomSeverity / 2.5));
      const today = editingTime ? new Date(editingTime) : new Date();
      let hours = parseInt(symptomHour, 10);
      if (symptomAmPm === "PM" && hours !== 12) hours += 12;
      if (symptomAmPm === "AM" && hours === 12) hours = 0;
      if (!editingTime || hours !== today.getHours() || Number(symptomMinute) !== today.getMinutes()) {
        today.setHours(hours, Number(symptomMinute), 0, 0);
      }

      const url = editingEventId 
        ? `/api/journal/symptoms/${editingEventId}`
        : "/api/journal/symptom";
        
      const method = editingEventId ? "PUT" : "POST";

      const res = await fetch(url, {
        method,
        headers: { 
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          symptom_name: symptomType,
          severity: scaledSeverity,
          logged_at: today.toISOString(),
          source: "manual"
        })
      });
      if (!res.ok) throw new Error("Failed to log symptom");
      
      setSymptomType("");
      setSymptomSeverity(5);
      setEditingEventId(null);
      fetchTimeline();
    } catch (err) {
      alert("Error logging symptom");
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleQuickLog = async <Kind extends keyof QuickLogs>(type: Kind, payload: QuickLogs[Kind]) => {
    if (!user) {
      router.push("/login");
      return;
    }
    setIsSubmitting(true);
    try {
      const res = await fetch(`/api/journal/${type}`, {
        method: "POST",
        headers: { 
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({ ...payload, date: new Date().toISOString() })
      });
      if (!res.ok) throw new Error(`Failed to log ${type}`);
      const data = await res.json();
      if (data.status === "updated") {
        alert(`Updated today's ${type} successfully!`);
      } else {
        alert(`Logged ${type} successfully!`);
      }
    } catch (err) {
      alert(`Error logging ${type}`);
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (id: string, type: string) => {
    if (!confirm("Are you sure you want to delete this?")) return;
    try {
      const url = type === "meal" 
        ? `/api/journal/meals/${id}`
        : `/api/journal/symptoms/${id}`;
        
      const res = await fetch(url, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) fetchTimeline();
    } catch (err) {
      console.error(err);
    }
  };

  const handleEdit = (event: TimelineEvent) => {
    setActiveTab(event.type);
    setEditingEventId(event.id);
    
    const time = event.time;
    let hours = time.getHours();
    const ampm = hours >= 12 ? "PM" : "AM";
    hours = hours % 12 || 12;
    
    if (event.type === "meal") {
      setMealName(event.food_name_raw);
      setMealHour(hours.toString().padStart(2, '0'));
      setMealMinute(time.getMinutes().toString().padStart(2, '0'));
      setMealAmPm(ampm);
    } else {
      setSymptomType(event.symptom_name);
      setSymptomSeverity((event.severity || 1) * 2.5); // scale back up to 1-10
      setSymptomHour(hours.toString().padStart(2, '0'));
      setSymptomMinute(time.getMinutes().toString().padStart(2, '0'));
      setSymptomAmPm(ampm);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 h-full">
      {/* Left Column: Log Form */}
      <div className="lg:col-span-1 space-y-6">
        <div className="glass p-6 rounded-2xl flex flex-col gap-6">
          <h2 className="text-xl font-bold flex items-center gap-2">
            <Plus className="text-primary" />
            {editingEventId ? "Edit Entry" : "New Entry"}
          </h2>
          
          <div className="flex flex-wrap bg-black/20 p-1 rounded-xl gap-1">
            <button
              onClick={() => { setActiveTab("meal"); setEditingEventId(null); }}
              className={cn(
                "flex-1 py-2 text-xs font-medium rounded-lg transition-colors flex items-center justify-center gap-1 min-w-[30%]",
                activeTab === "meal" ? "bg-white/10 text-white shadow-sm" : "text-muted-foreground hover:text-white"
              )}
            >
              <Utensils size={14} /> Meal
            </button>
            <button
              onClick={() => { setActiveTab("symptom"); setEditingEventId(null); }}
              className={cn(
                "flex-1 py-2 text-xs font-medium rounded-lg transition-colors flex items-center justify-center gap-1 min-w-[30%]",
                activeTab === "symptom" ? "bg-white/10 text-white shadow-sm" : "text-muted-foreground hover:text-white"
              )}
            >
              <Activity size={14} /> Symptom
            </button>
            <button
              onClick={() => { setActiveTab("sleep"); setEditingEventId(null); }}
              className={cn(
                "flex-1 py-2 text-xs font-medium rounded-lg transition-colors flex items-center justify-center gap-1 min-w-[30%]",
                activeTab === "sleep" ? "bg-white/10 text-white shadow-sm" : "text-muted-foreground hover:text-white"
              )}
            >
              Sleep
            </button>
            <button
              onClick={() => { setActiveTab("stress"); setEditingEventId(null); }}
              className={cn(
                "flex-1 py-2 text-xs font-medium rounded-lg transition-colors flex items-center justify-center gap-1 min-w-[30%]",
                activeTab === "stress" ? "bg-white/10 text-white shadow-sm" : "text-muted-foreground hover:text-white"
              )}
            >
              Stress
            </button>
            <button
              onClick={() => { setActiveTab("water"); setEditingEventId(null); }}
              className={cn(
                "flex-1 py-2 text-xs font-medium rounded-lg transition-colors flex items-center justify-center gap-1 min-w-[30%]",
                activeTab === "water" ? "bg-white/10 text-white shadow-sm" : "text-muted-foreground hover:text-white"
              )}
            >
              Water
            </button>
            <button
              onClick={() => { setActiveTab("exercise"); setEditingEventId(null); }}
              className={cn(
                "flex-1 py-2 text-xs font-medium rounded-lg transition-colors flex items-center justify-center gap-1 min-w-[30%]",
                activeTab === "exercise" ? "bg-white/10 text-white shadow-sm" : "text-muted-foreground hover:text-white"
              )}
            >
              Exercise
            </button>
          </div>

          {activeTab === "meal" && (
            <div className="space-y-4">
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Food Name
                </label>
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" size={16} />
                  <input
                    type="text"
                    value={mealName}
                    onChange={(e) => setMealName(e.target.value)}
                    placeholder="Search INDB (e.g. Masala Dosa)"
                    className="w-full bg-black/20 border border-white/10 rounded-xl pl-10 pr-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors"
                  />
                </div>
              </div>
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Time
                </label>
                <div className="flex gap-2">
                  <select
                    value={mealHour}
                    onChange={(e) => setMealHour(e.target.value)}
                    className="flex-1 bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none text-center"
                  >
                    {Array.from({length: 12}, (_, i) => i + 1).map(h => (
                      <option key={h} value={h.toString().padStart(2, '0')} className="bg-[#111113]">
                        {h.toString().padStart(2, '0')}
                      </option>
                    ))}
                  </select>
                  <span className="flex items-center text-muted-foreground font-bold">:</span>
                  <select
                    value={mealMinute}
                    onChange={(e) => setMealMinute(e.target.value)}
                    className="flex-1 bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none text-center"
                  >
                    {Array.from({length: 60}, (_, i) => i).map(m => (
                      <option key={m} value={m.toString().padStart(2, '0')} className="bg-[#111113]">
                        {m.toString().padStart(2, '0')}
                      </option>
                    ))}
                  </select>
                  <select
                    value={mealAmPm}
                    onChange={(e) => setMealAmPm(e.target.value)}
                    className="flex-1 bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none text-center font-semibold"
                  >
                    <option value="AM" className="bg-[#111113]">AM</option>
                    <option value="PM" className="bg-[#111113]">PM</option>
                  </select>
                </div>
              </div>
              <div className="flex gap-2">
                <button 
                  onClick={handleLogMeal}
                  disabled={isSubmitting}
                  className="flex-1 bg-primary hover:bg-primary/90 text-white py-3 rounded-xl font-medium transition-colors mt-4 shadow-lg shadow-primary/20 disabled:opacity-50"
                >
                  {isSubmitting ? "Saving..." : editingEventId ? "Update Meal" : "Log Meal"}
                </button>
                {editingEventId && (
                   <button 
                    onClick={() => { setEditingEventId(null); setMealName(""); }}
                    className="flex-1 bg-white/10 hover:bg-white/20 text-white py-3 rounded-xl font-medium transition-colors mt-4"
                  >
                    Cancel
                  </button>
                )}
              </div>
            </div>
          )}
          
          {activeTab === "symptom" && (
            <div className="space-y-4">
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Symptom Type
                </label>
                <select
                  value={symptomType}
                  onChange={(e) => setSymptomType(e.target.value)}
                  className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none [color-scheme:dark]"
                >
                  <option value="" disabled className="bg-[#111113]">Select symptom</option>
                  <optgroup label="Digestive" className="bg-[#111113] text-muted-foreground font-bold">
                    <option value="bloating" className="text-foreground font-normal">Bloating</option>
                    <option value="gas" className="text-foreground font-normal">Gas</option>
                    <option value="stomach_pain" className="text-foreground font-normal">Stomach Pain</option>
                    <option value="abdominal_cramps" className="text-foreground font-normal">Abdominal Cramps</option>
                    <option value="heartburn" className="text-foreground font-normal">Heartburn</option>
                    <option value="acid_reflux" className="text-foreground font-normal">Acid Reflux</option>
                    <option value="nausea" className="text-foreground font-normal">Nausea</option>
                    <option value="vomiting" className="text-foreground font-normal">Vomiting</option>
                    <option value="diarrhea" className="text-foreground font-normal">Diarrhea</option>
                    <option value="constipation" className="text-foreground font-normal">Constipation</option>
                  </optgroup>
                  <optgroup label="Skin" className="bg-[#111113] text-muted-foreground font-bold">
                    <option value="itching" className="text-foreground font-normal">Itching</option>
                    <option value="rash" className="text-foreground font-normal">Rash</option>
                    <option value="hives" className="text-foreground font-normal">Hives</option>
                  </optgroup>
                  <optgroup label="General" className="bg-[#111113] text-muted-foreground font-bold">
                    <option value="headache" className="text-foreground font-normal">Headache</option>
                    <option value="fatigue" className="text-foreground font-normal">Fatigue</option>
                  </optgroup>
                </select>
              </div>
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Severity (1-10) - {symptomSeverity}
                </label>
                <input
                  type="range"
                  min="1"
                  max="10"
                  value={symptomSeverity}
                  onChange={(e) => setSymptomSeverity(parseInt(e.target.value, 10))}
                  className="w-full accent-primary"
                />
              </div>
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Time
                </label>
                <div className="flex gap-2">
                  <select
                    value={symptomHour}
                    onChange={(e) => setSymptomHour(e.target.value)}
                    className="flex-1 bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none text-center"
                  >
                    {Array.from({length: 12}, (_, i) => i + 1).map(h => (
                      <option key={h} value={h.toString().padStart(2, '0')} className="bg-[#111113]">
                        {h.toString().padStart(2, '0')}
                      </option>
                    ))}
                  </select>
                  <span className="flex items-center text-muted-foreground font-bold">:</span>
                  <select
                    value={symptomMinute}
                    onChange={(e) => setSymptomMinute(e.target.value)}
                    className="flex-1 bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none text-center"
                  >
                    {Array.from({length: 60}, (_, i) => i).map(m => (
                      <option key={m} value={m.toString().padStart(2, '0')} className="bg-[#111113]">
                        {m.toString().padStart(2, '0')}
                      </option>
                    ))}
                  </select>
                  <select
                    value={symptomAmPm}
                    onChange={(e) => setSymptomAmPm(e.target.value)}
                    className="flex-1 bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none text-center font-semibold"
                  >
                    <option value="AM" className="bg-[#111113]">AM</option>
                    <option value="PM" className="bg-[#111113]">PM</option>
                  </select>
                </div>
              </div>
              <div className="flex gap-2">
                <button 
                  onClick={handleLogSymptom}
                  disabled={isSubmitting}
                  className="flex-1 bg-rose-500 hover:bg-rose-500/90 text-white py-3 rounded-xl font-medium transition-colors mt-4 shadow-lg shadow-rose-500/20 disabled:opacity-50"
                >
                  {isSubmitting ? "Saving..." : editingEventId ? "Update Symptom" : "Log Symptom"}
                </button>
                {editingEventId && (
                   <button 
                    onClick={() => { setEditingEventId(null); setSymptomType(""); }}
                    className="flex-1 bg-white/10 hover:bg-white/20 text-white py-3 rounded-xl font-medium transition-colors mt-4"
                  >
                    Cancel
                  </button>
                )}
              </div>
            </div>
          )}

          {activeTab === "sleep" && (
            <div className="space-y-4">
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Hours Slept - {sleepHours}h
                </label>
                <input type="range" min="1" max="16" step="0.5" value={sleepHours} onChange={(e) => setSleepHours(parseFloat(e.target.value) || 0)} className="w-full accent-primary" />
              </div>
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Quality (1-10) - {sleepQuality}
                </label>
                <input type="range" min="1" max="10" value={sleepQuality} onChange={(e) => setSleepQuality(parseInt(e.target.value, 10) || 0)} className="w-full accent-primary" />
              </div>
              <button onClick={() => handleQuickLog("sleep", { hours_slept: sleepHours, quality_score: sleepQuality })} disabled={isSubmitting} className="w-full bg-primary hover:bg-primary/90 text-white py-3 rounded-xl font-medium mt-4 shadow-lg shadow-primary/20">
                Log Sleep
              </button>
            </div>
          )}

          {activeTab === "stress" && (
            <div className="space-y-4">
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Stress Level (1-10) - {stressLevel}
                </label>
                <input type="range" min="1" max="10" value={stressLevel} onChange={(e) => setStressLevel(parseInt(e.target.value, 10) || 0)} className="w-full accent-rose-500" />
              </div>
              <button onClick={() => handleQuickLog("stress", { stress_level: stressLevel })} disabled={isSubmitting} className="w-full bg-rose-500 hover:bg-rose-500/90 text-white py-3 rounded-xl font-medium mt-4 shadow-lg shadow-rose-500/20">
                Log Stress
              </button>
            </div>
          )}

          {activeTab === "water" && (
            <div className="space-y-4">
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Glasses of Water
                </label>
                <div className="flex items-center gap-4">
                  <button onClick={() => setWaterGlasses(Math.max(1, waterGlasses - 1))} className="bg-white/10 p-3 rounded-xl hover:bg-white/20">-</button>
                  <span className="text-2xl font-bold flex-1 text-center">{waterGlasses}</span>
                  <button onClick={() => setWaterGlasses(waterGlasses + 1)} className="bg-white/10 p-3 rounded-xl hover:bg-white/20">+</button>
                </div>
              </div>
              <button onClick={() => handleQuickLog("water", { glasses_consumed: waterGlasses })} disabled={isSubmitting} className="w-full bg-blue-500 hover:bg-blue-500/90 text-white py-3 rounded-xl font-medium mt-4 shadow-lg shadow-blue-500/20">
                Log Water
              </button>
            </div>
          )}

          {activeTab === "exercise" && (
            <div className="space-y-4">
              <div>
                <label className="text-xs text-muted-foreground uppercase font-bold tracking-wider mb-2 block">
                  Exercise Type
                </label>
                <select value={exerciseType} onChange={(e) => setExerciseType(e.target.value)} className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground">
                  <option value="cardio" className="bg-[#111113]">Cardio</option>
                  <option value="strength" className="bg-[#111113]">Strength Training</option>
                  <option value="yoga" className="bg-[#111113]">Yoga / Stretching</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Duration (minutes)</label>
                <input type="number" value={exerciseMinutes === 0 ? "" : exerciseMinutes} onChange={(e) => setExerciseMinutes(parseInt(e.target.value, 10) || 0)} className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground" />
              </div>
              <button onClick={() => handleQuickLog("exercise", { type: exerciseType, duration_minutes: exerciseMinutes })} disabled={isSubmitting} className="w-full bg-green-500 hover:bg-green-500/90 text-white py-3 rounded-xl font-medium mt-4 shadow-lg shadow-green-500/20">
                Log Exercise
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Right Column: Timeline */}
      <div className="lg:col-span-2 glass rounded-2xl flex flex-col overflow-hidden relative border border-white/10">
        <div className="p-6 border-b border-white/10 flex items-center justify-between bg-black/10">
          <h2 className="text-xl font-bold flex items-center gap-2">
            <Calendar className="text-primary" />
            Today&apos;s Timeline
          </h2>
        </div>
        <div className="flex-1 p-8 overflow-y-auto relative">
          {/* Vertical Line */}
          <div className="absolute top-0 bottom-0 left-[2.4rem] w-px bg-white/10" />

          <div className="space-y-8 relative">
            {isLoading || (token && loadingTimeline) ? (
              <div className="text-center py-10 text-muted-foreground">Loading timeline...</div>
            ) : !user ? (
              <div className="text-center py-10 text-muted-foreground">Please log in to see your timeline.</div>
            ) : timelineEvents.length === 0 ? (
              <div className="text-center py-10 text-muted-foreground">No meals or symptoms logged today.</div>
            ) : (
              timelineEvents.map((event) => (
                <div key={event.id} className="flex gap-6 group">
                  <div className={cn(
                    "w-4 h-4 rounded-full ring-4 mt-1 relative z-10 shrink-0",
                    event.type === "meal" ? "bg-emerald-500 ring-emerald-500/20" : "bg-rose-500 ring-rose-500/20"
                  )} />
                  <div className="glass p-5 rounded-xl border border-white/10 flex-1 hover:border-white/20 transition-colors">
                    <div className="flex justify-between items-start mb-2">
                      <h3 className={cn(
                        "font-semibold text-lg flex items-center flex-wrap gap-2",
                        event.type === "meal" ? "text-emerald-100" : "text-rose-100"
                      )}>
                        {event.type === "meal" ? (
                          <>
                            <span>{event.food_name_raw}</span>
                            {event.food_name_resolved && event.food_name_resolved.toLowerCase() !== event.food_name_raw.toLowerCase() && (
                              <span className="text-muted-foreground text-sm font-normal">→ {event.food_name_resolved}</span>
                            )}
                            {event.decomposition_status === "unknown" && (
                              <span className="px-2 py-0.5 rounded text-[10px] font-bold tracking-wider bg-amber-500/20 text-amber-300 border border-amber-500/30">
                                UNKNOWN FOOD
                              </span>
                            )}
                          </>
                        ) : (
                          event.symptom_name
                        )}
                      </h3>
                      <div className="flex items-center gap-3">
                        <div className="flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                          <button onClick={() => handleEdit(event)} className="p-1.5 text-blue-400 hover:bg-blue-400/20 rounded-md transition-colors"><Edit2 size={14} /></button>
                          <button onClick={() => handleDelete(event.id, event.type)} className="p-1.5 text-rose-400 hover:bg-rose-400/20 rounded-md transition-colors"><Trash2 size={14} /></button>
                        </div>
                        <span className="text-xs text-muted-foreground bg-black/30 px-2 py-1 rounded-md whitespace-nowrap">
                          {event.time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </span>
                      </div>
                    </div>
                    {event.type === "symptom" && (
                      <div className="flex items-center gap-3">
                        <div className="h-2 w-24 bg-black/30 rounded-full overflow-hidden">
                          <div className="h-full bg-rose-500" style={{ width: `${(event.severity / 4) * 100}%` }} />
                        </div>
                        <span className="text-xs text-rose-300">Severity: {event.severity}/4</span>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
