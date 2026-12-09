export type DashboardMeal = {
  id: string;
  food_name_raw: string;
  food_name_resolved?: string | null;
  decomposition_status?: string;
  logged_at: string;
};

export type DashboardSymptom = {
  id: string;
  symptom_name: string;
  severity: number;
  logged_at: string;
};

type Ingredient = { ingredient_name: string };

export type Dashboard = {
  today?: {
    meals_count?: number;
    symptoms_count?: number;
    digestive_score?: number;
    meals?: DashboardMeal[];
    symptoms?: DashboardSymptom[];
  };
  insights?: {
    caution_ingredients?: (Ingredient & { reaction_rate: number })[];
    safe_ingredients?: Ingredient[];
    insufficient_data?: Ingredient[];
    total_logged_days?: number;
    total_evidence_records?: number;
    data_warning?: string | null;
  };
};
