"use client";

import { useState, useEffect } from "react";
import { Search, ChevronRight, Apple, ArrowLeft } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

type FoodResult = {
  id: string;
  name: string;
  category: string;
  calories: number;
  protein: number;
  fat: number;
  carbs: number;
  fibre: number;
  ingredients: { ingredient_name: string }[];
};

type FoodApiResult = {
  id?: string;
  _id?: string;
  canonical_name?: string;
  name?: string;
  category?: string;
  cuisine?: string;
  nutrition?: Partial<Record<"calories_kcal" | "protein_g" | "fat_g" | "carbs_g" | "fibre_g", number>>;
  ingredients?: FoodResult["ingredients"];
};

export default function FoodPage() {
  const [query, setQuery] = useState("");
  const [foods, setFoods] = useState<FoodResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [selectedFood, setSelectedFood] = useState<FoodResult | null>(null);
  const { token } = useAuth();

  useEffect(() => {
    if (!query.trim() || !token) return;
    const controller = new AbortController();

    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = await fetch(`/api/food/search?q=${encodeURIComponent(query.trim())}`, {
          headers: {
            Authorization: `Bearer ${token}`
          },
          signal: controller.signal,
        });
        if (!res.ok) return;
        const data: { results?: FoodApiResult[] } = await res.json();
        if (data.results && !controller.signal.aborted) {
          setFoods(data.results.map((f) => ({
            id: f.id || f._id || f.canonical_name || f.name || "",
            name: f.canonical_name || f.name || "Unknown",
            category: f.category || f.cuisine || "General",
            calories: f.nutrition?.calories_kcal || 0,
            protein: f.nutrition?.protein_g || 0,
            fat: f.nutrition?.fat_g || 0,
            carbs: f.nutrition?.carbs_g || 0,
            fibre: f.nutrition?.fibre_g || 0,
            ingredients: f.ingredients || [],
          })));
        }
      } catch (err) {
        if (!controller.signal.aborted) console.error(err);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 300);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, token]);

  const handleSelect = (food: FoodResult) => {
    setSelectedFood(food);
    setShowSuggestions(false);
    setQuery(food.name);
  };

  return (
    <div className="max-w-4xl mx-auto h-full flex flex-col gap-8">
      <div className="glass p-8 rounded-2xl border border-white/10 text-center relative z-20">
        <h1 className="text-3xl font-bold mb-4">INDB Food Search</h1>
        <p className="text-muted-foreground mb-8">
          Search the Internal Database for ingredients, macros, and similar meals.
        </p>
        
        <div className="relative max-w-2xl mx-auto">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-muted-foreground" size={20} />
          <input
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setFoods([]);
              setLoading(false);
              setShowSuggestions(true);
              if (selectedFood) setSelectedFood(null);
            }}
            onFocus={() => setShowSuggestions(true)}
            placeholder="Search for a food (e.g., Sambar)..."
            className="w-full bg-black/40 border border-white/10 rounded-full pl-12 pr-6 py-4 text-lg focus:outline-none focus:border-primary/50 focus:ring-1 focus:ring-primary/50 text-foreground transition-all"
          />
          
          {showSuggestions && query.trim() !== "" && (
            <div className="absolute top-full left-0 w-full mt-2 bg-[#1c1c1e] border border-white/10 rounded-2xl shadow-2xl overflow-y-auto flex flex-col max-h-80 z-50 text-left">
              {loading && <div className="p-4 text-center text-muted-foreground">Searching...</div>}
              
              {!loading && foods.map(food => (
                <div 
                  key={food.id} 
                  onClick={() => handleSelect(food)}
                  className="p-4 border-b border-white/5 hover:bg-white/10 cursor-pointer flex items-center justify-between transition-colors last:border-0"
                >
                  <div className="flex items-center gap-4">
                    <div className="w-10 h-10 rounded-xl bg-primary/20 flex items-center justify-center text-primary shrink-0">
                      <Apple size={20} />
                    </div>
                    <div>
                      <div className="font-bold text-md">{food.name}</div>
                      <div className="text-xs text-muted-foreground uppercase tracking-wider">{food.category}</div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold">{food.calories} kcal</span>
                    <ChevronRight size={16} className="text-muted-foreground" />
                  </div>
                </div>
              ))}
              
              {!loading && foods.length === 0 && (
                <div className="p-4 text-center text-muted-foreground">No foods found matching &quot;{query}&quot;</div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto space-y-4 relative z-10">
        {!selectedFood ? (
          <div className="h-full flex flex-col items-center justify-center text-muted-foreground opacity-50">
            <Search size={48} className="mb-4" />
            <p>Start typing above to search the database</p>
          </div>
        ) : (
          <div className="glass p-8 rounded-2xl border border-white/10 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <button 
              onClick={() => setSelectedFood(null)}
              className="flex items-center gap-2 text-muted-foreground hover:text-white transition-colors mb-6 text-sm font-medium"
            >
              <ArrowLeft size={16} /> Back to search
            </button>
            
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-6">
                <div className="w-20 h-20 rounded-2xl bg-primary/20 flex items-center justify-center text-primary shrink-0 shadow-lg shadow-primary/10">
                  <Apple size={40} />
                </div>
                <div>
                  <h2 className="text-3xl font-bold mb-1">{selectedFood.name}</h2>
                  <span className="inline-block px-3 py-1 bg-white/10 rounded-lg text-sm uppercase tracking-wider font-semibold text-muted-foreground">
                    {selectedFood.category}
                  </span>
                </div>
              </div>
            </div>
            
            <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="bg-black/30 p-4 rounded-xl border border-white/5">
                <div className="text-muted-foreground text-sm mb-1">Calories</div>
                <div className="text-2xl font-bold">{selectedFood.calories} <span className="text-sm font-normal text-muted-foreground">kcal</span></div>
                <div className="text-xs text-muted-foreground mt-1">per 100g</div>
              </div>
              <div className="bg-black/30 p-4 rounded-xl border border-white/5">
                <div className="text-muted-foreground text-sm mb-1">Protein</div>
                <div className="text-2xl font-bold">{selectedFood.protein} <span className="text-sm font-normal text-muted-foreground">g</span></div>
                <div className="text-xs text-muted-foreground mt-1">per 100g</div>
              </div>
              <div className="bg-black/30 p-4 rounded-xl border border-white/5">
                <div className="text-muted-foreground text-sm mb-1">Carbs</div>
                <div className="text-2xl font-bold">{selectedFood.carbs} <span className="text-sm font-normal text-muted-foreground">g</span></div>
                <div className="text-xs text-muted-foreground mt-1">per 100g</div>
              </div>
              <div className="bg-black/30 p-4 rounded-xl border border-white/5">
                <div className="text-muted-foreground text-sm mb-1">Fibre</div>
                <div className="text-2xl font-bold">{selectedFood.fibre} <span className="text-sm font-normal text-muted-foreground">g</span></div>
                <div className="text-xs text-muted-foreground mt-1">per 100g</div>
              </div>
            </div>

            <div className="mt-8 bg-black/30 p-6 rounded-xl border border-white/5">
              <h3 className="text-lg font-bold mb-4">Base Ingredients</h3>
              {selectedFood.ingredients && selectedFood.ingredients.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {selectedFood.ingredients.map((ing, idx) => (
                    <span key={idx} className="px-3 py-1 bg-white/5 border border-white/10 rounded-full text-sm">
                      {ing.ingredient_name}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-muted-foreground text-sm">No ingredient breakdown available.</p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
