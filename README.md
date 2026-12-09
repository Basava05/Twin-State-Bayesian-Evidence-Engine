# 🌿 Personal Gut Health Tracker & Evidence Engine

> An ingredient-level food and symptom journal with Bayesian evidence estimates and an evidence-grounded chat.

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111.0-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16_App_Router-000000?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-7.0_%7C_Beanie-47A248?style=for-the-badge&logo=mongodb&logoColor=white)](https://www.mongodb.com/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11.9-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose_Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![LangChain Core](https://img.shields.io/badge/LangChain_Core-1.2.18-1C3C3C?style=for-the-badge)](./backend/requirements.txt)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.0.10-1C3C3C?style=for-the-badge)](./docs/chat-orchestration.md)

---

## 📸 System Showcase

| **1. Regional Food Search & Atomic Deconstruction** | **2. Gut Health Insights Dashboard (User 2)** |
|:---:|:---:|
| ![Food Search & Ingredient Breakdown](./food_search_Image.jpg) | ![Gut Health Insights Dashboard for User 2](./insight_image_of_user_2.jfif) |
| *Breaks down supported dishes into ingredients and shows available allergen and nutrition information.* | *Shows ingredient-level exposure counts, estimates, and uncertainty.* |

### 3. Evidence-Grounded AI Chat (User 2)

![AI Chat Summary & Grounded RAG](./ai_Chat_Summary_for_user2.jfif)

*Chat explains evidence from the user's journal and can report when there is too little data.*

---

## 💡 Problem and Approach

A dish such as masala dosa or sambar contains several ingredients. If symptoms follow a meal, a dish-level log alone cannot tell which ingredient mattered. Some ingredients often appear together, others are eaten almost daily, and people may log more often when they feel unwell.

This project breaks supported dishes into ingredients, records exposures with and without linked symptoms, and shows how much evidence each estimate has behind it. The patterns are observational and cannot identify a cause on their own.

---

## 🔬 Research and Implementation

### 1. Atomic Ingredient Decomposition & Regional Alias Resolution

- Employs the **INDB (Indian Nutrient Databank)** knowledge graph containing over 300 curated regional dishes and 170+ atomic ingredients.
- Built-in phonetic and colloquial alias mapper translates vernacular dish names (e.g., *Mosaranna*, *Thayir Sadam*, *Daddojanam* → `Curd Rice`; *Saaru*, *Charu* → `Rasam`) before resolving into granular constituents.

### 2. Twin-State Bayesian Evidence Engine (Beta-Binomial Model)

- For each ingredient, let $n$ be the number of logged exposures and $k$ the number linked to a qualifying symptom. The model updates a Beta prior as follows:

  $$\text{Prior: } \text{Beta}(\alpha_0, \beta_0) \quad \xrightarrow{+\text{Exposures}, +\text{Reactions}} \quad \text{Posterior: } \text{Beta}(\alpha_0 + k, \beta_0 + n - k)$$

- Generates **$95\%$ Credible Intervals** $[\theta_{\text{lower}}, \theta_{\text{upper}}]$. When data is thin, intervals widen transparently to reflect genuine uncertainty.

### 3. Meal Linking and Co-Occurrence

- New automatically linked symptoms use a configurable **six-hour lookback** by default. This is an engineering setting, not a clinical cutoff. More than one meal can fall inside the window.
- Each ingredient pair is counted once per meal. Linking a symptom changes a meal's reaction state without adding another exposure or double-counting the pair.
- Editing or deleting a journal entry rebuilds that user's evidence from the saved records. Changing the default lookback does not relink historical symptoms automatically.
- Co-occurrence and logging warnings help explain why ingredients that often appear together can be difficult to separate.

### 4. Evidence-Grounded Chat with LangChain Core and LangGraph

The Bayesian engine computes exposure counts, posterior estimates, and credible intervals **before** the explanation workflow runs. The chat layer does not calculate or change those statistics.

| Component | What it does |
|:---|:---|
| **Evidence retrieval** | Fetches the relevant ingredient evidence from the user's journal and builds an evidence snapshot. |
| **LangGraph** | Routes the explanation. Insufficient evidence goes directly to a deterministic response. Otherwise, the workflow tries model generation and falls back if the model errors or returns a blank answer. |
| **LangChain Core** | Uses a `PromptTemplate` and a runnable to format the question and evidence snapshot and call the configured provider. |
| **Gemini** | Optional provider for generated explanations. Without an API key, the workflow can still summarize stored evidence for supported queries. |

This is a small workflow, not an autonomous agent. The API returns the evidence alongside the explanation and stores it with the chat. Grounding helps limit unsupported claims but does not guarantee model accuracy. See [chat orchestration](./docs/chat-orchestration.md) for details.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    User[User] --> FE[Next.js frontend]
    FE -->|Same-origin API proxy and JWT| API[FastAPI]
    API --> Journal[Meal and symptom journal]
    Journal --> Foods[(Food and ingredient catalog)]
    Journal --> Engine[Twin-State Bayesian engine]
    Engine --> Evidence[(IngredientEvidence in MongoDB)]
    API --> Chat[Chat service]
    Evidence --> Chat
    Chat --> Route{LangGraph explanation workflow}
    Route -->|Insufficient evidence| Fallback[Deterministic summary]
    Route -->|Evidence available| Prompt[LangChain Core prompt and runnable]
    Prompt --> Gemini[Optional Gemini model]
    Gemini -->|Error or blank response| Fallback
    Gemini -->|Generated explanation| Response[Response and evidence snapshot]
    Fallback --> Response
    Response --> History[(Chat history in MongoDB)]
    Response --> FE
```

---

## 💻 Tech Stack

| Layer | Technology | Description |
|:---|:---|:---|
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript | Journal, food search, insights, and chat |
| **Styling & UI** | **Tailwind CSS + Framer Motion** | Glassmorphism design tokens, micro-interactions, responsive dashboard |
| **Backend** | **FastAPI (Python 3.11)** | High-performance asynchronous REST API with OpenAPI autodocs |
| **Database** | **MongoDB 7.0 + Beanie ODM** | Asynchronous document ODM with Motor driver |
| **Statistical Engine** | **SciPy (Beta-Binomial)** | Conjugate Bayesian updating, quantile credible intervals |
| **Embeddings** | **Sentence-Transformers** | `all-MiniLM-L6-v2` generating 384-dimensional semantic vectors |
| **Chat Workflow** | LangGraph + LangChain Core | Conditional routing, prompt formatting, and provider calls |
| **Model Provider** | Google Gemini (optional) | Model-generated explanations alongside deterministic fallback |
| **Containerization** | **Docker & Docker Compose** | Multi-service local and cloud deployment orchestration |

---

## 🗄️ Database Schema Highlights

```mermaid
erDiagram
    %% Core Entities
    User ||--o{ MealLog : logs
    User ||--o{ SymptomLog : logs
    User ||--o{ ContextLog : logs
    User ||--o{ IngredientEvidence : has
    User ||--o{ ChatSession : initiates

    %% Food Knowledge Graph
    Food ||--o{ FoodIngredientEntry : embeds
    Ingredient ||--o{ IngredientFlags : embeds
    Food ||--|| Provenance : embeds
    Ingredient ||--|| Provenance : embeds
    Food ||--|| NutritionInfo : embeds
    Ingredient ||--|| NutritionInfo : embeds
    Food ||--o| FoodEmbedding : possesses

    %% Journal & Logging
    MealLog ||--o| Food : references
    SymptomLog }|--o{ MealLog : links_to

    %% Twin-State Evidence Engine
    IngredientEvidence ||--|| Ingredient : tracks

    %% AI & Chat
    ChatSession ||--o{ ChatMessage : contains
    ChatMessage ||--o| AIRecommendation : references

    User {
        string id PK
        string email
        string full_name
        string hashed_password
        dict profile
        bool is_active
        bool is_admin
    }

    Food {
        string id PK
        string canonical_name
        list aliases
        string cuisine
        string category
        string decomposition_status
        bool is_verified
        bool is_vegetarian
        bool is_vegan
    }

    FoodIngredientEntry {
        string ingredient_id
        string ingredient_name
        float quantity_g
        string source_dataset
    }

    Ingredient {
        string id PK
        string canonical_name
        list aliases
        string category
        list allergens
    }

    FoodEmbedding {
        string id PK
        string food_id FK
        list embedding
        string embedding_text
    }

    IngredientEvidence {
        string id PK
        string user_id FK
        string ingredient_id FK
        string ingredient_name
        int evidence_count
        int exposure_count
        int reaction_count
        int no_reaction_count
        float avg_severity
        float credible_interval_lower
        float credible_interval_upper
        datetime last_occurrence
        datetime last_exposure_at
        datetime last_reaction_at
        list co_occurring_ingredient_ids
        list co_occurring_ingredient_names
        dict co_occurring_counts
    }

    MealLog {
        string id PK
        string user_id FK
        string food_id FK
        string food_name_raw
        list ingredient_snapshot
        string meal_type
        bool has_triggered_reaction
        datetime logged_at
    }

    SymptomLog {
        string id PK
        string user_id FK
        string symptom_name
        int severity
        bool is_red_flag
        list linked_meal_ids
        int auto_link_lookback_hours
        datetime logged_at
    }

    IngredientFlags {
        bool is_dairy
        bool is_gluten
        bool is_fermented
        bool is_high_oil
        bool is_high_fibre
        bool is_probiotic
        bool is_nightshade
        bool is_allium
    }

    ChatSession {
        string id PK
        string user_id FK
        string title
    }

    ChatMessage {
        string id PK
        string session_id FK
        string user_id FK
        string role
        string content
    }
```

The system is powered by MongoDB collections structured via Beanie ODM models:

- **`User`**: User credentials (bcrypt), profile preferences, dietary restrictions, admin flags.
- **`Food`**: Canonical names, dialectal aliases, regional cuisine, embedded `FoodIngredientEntry` list, and nutritional macros per 100g.
- **`Ingredient`**: Atomic ingredients with biochemical classification flags (`is_dairy`, `is_gluten`, `is_fermented`, `is_nightshade`, `is_allium`, `is_high_oil`).
- **`MealLog` & `SymptomLog`**: Timestamped meal and symptom event documents linked by chronological ingestion windows.
- **`IngredientEvidence`**: Twin-state evidence counters (`exposure_count`, `reaction_count`, `no_reaction_count`), average severity, Bayesian credible intervals (`credible_interval_lower`, `credible_interval_upper`), and co-occurrence frequency matrices.
- **`ChatSession` & `ChatMessage`**: Grounded chat logs linking AI recommendations directly to stored evidence snapshots.

---

## 🚀 Quickstart & Installation

### Option 1: Docker Compose

Ensure Docker Desktop is installed and running:

```powershell
# 1. Clone the repository
git clone https://github.com/Basava05/Twin-State-Bayesian-Evidence-Engine.git
cd Twin-State-Bayesian-Evidence-Engine

# 2. Create a local environment file only if one does not exist
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }

# 3. Build and start all services
docker compose up --build
```

- **Frontend**: [http://localhost:3000](http://localhost:3000)
- **Backend API**: [http://localhost:8000](http://localhost:8000)
- **Interactive Swagger Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

### Option 2: Local Manual Setup

#### 1. Start MongoDB

Ensure MongoDB is running locally on port `27017` (or provide your MongoDB Atlas cloud URI in `.env`):

```powershell
docker run -d --name food_mongo -p 127.0.0.1:27017:27017 mongo:7.0
```

#### 2. Configure Backend

```powershell
cd backend

# Create & activate Python virtual environment
python -m venv venv
.\venv\Scripts\activate   # On Linux/macOS: source venv/bin/activate

# Install dependencies
python -m pip install -r requirements.txt

# Configure environment variables
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Review MONGODB_URL. GEMINI_API_KEY is optional for offline evidence chat.
```

#### 3. Seed Knowledge Base & Ingest Data

```powershell
# Ingest INDB foods, ingredients, recipes, and semantic embeddings
python -m data_pipeline.ingest_indb

# Heal missing ingredient decompositions
python -m data_pipeline.heal_food_ingredients
```

#### 4. Launch Backend API Server

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

#### 5. Launch Frontend (In a separate terminal)

```powershell
cd frontend
npm ci --legacy-peer-deps
npm run dev
```

Navigate to **[http://localhost:3000](http://localhost:3000)**.

---

## 🔑 Accounts, Privacy, and Deployment

Register a normal account on the [Sign Up page](http://localhost:3000/signup). New installations do not create an administrator unless `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` are explicitly set. Remove those environment variables after provisioning and keep existing administrator credentials out of source control. An old administrator using the legacy demo password must be secured or removed before production startup; local upgrades do not silently change or delete accounts.

For deployment, set `APP_ENV=production`, a unique random `JWT_SECRET_KEY`, and the frontend server’s `BACKEND_URL` to the backend base URL before building Next.js. Browser requests use the same-origin `/api` proxy. Do not expose MongoDB directly to the internet. For live chat, set `GEMINI_API_KEY` and a supported `GEMINI_MODEL` in the backend environment. If an older local `.env` still specifies Gemini 1.5, update that setting to a model supported by your key, such as `gemini-3.8-flash`, then restart the backend.

---

## 📡 Key API Endpoints

| Category | Method | Endpoint | Description |
|:---|:---|:---|:---|
| **Auth** | `POST` | `/api/auth/register` | Register new user account |
| **Auth** | `POST` | `/api/auth/login` | Authenticate and obtain JWT bearer token |
| **Journal** | `POST` | `/api/journal/meal` | Log a meal with automatic ingredient decomposition |
| **Journal** | `POST` | `/api/journal/symptom` | Log a symptom event; the API uses a severity scale of 1–4 |
| **Food** | `GET` | `/api/food/search?q={query}` | Search foods across canonical names and regional aliases |
| **Food** | `GET` | `/api/food/{id}` | Retrieve full food profile, ingredients, and nutrition |
| **Food** | `GET` | `/api/food/{id}/similar` | Find semantically similar dishes using embedding vectors |
| **Insights** | `GET` | `/api/insights/dashboard` | Retrieve recent journal totals and an ingredient-evidence summary |
| **Chat** | `POST` | `/api/chat/` | Explain saved ingredient evidence and return the evidence snapshot |
| **Privacy** | `GET` | `/api/users/export` | Download account-owned records, including chats and recommendations |
| **Privacy** | `DELETE` | `/api/users/delete-account` | Delete account-owned records without removing the shared food catalog |

---

## 🧪 Benchmark Evaluation (10 Synthetic Personas)

The benchmark design uses 10 synthetic user archetypes. The full `synthetic_10_users.json` dataset is not tracked in this checkout, so the 10-user study cannot be reproduced from this repo alone. Scenarios include:

1. **Clean Single Trigger**: Isolated ingredient sensitivity (e.g., lactose in paneer).
2. **Strict Collinearity**: Inseparable ingredient pairs (e.g., chickpea + chole masala) to evaluate confounding resolution.
3. **Sparse / Under-Logged**: Irregular diary keeping to test Bayesian credible interval widening.
4. **Symptom-Only Logging Bias**: Users who only record meals when feeling distress.
5. **Multi-Symptom / Delayed Response**: Non-linear latency windows between meal ingestion and symptom onset.

Compare lookback settings on the same versioned synthetic histories, using a fresh disposable database for each run and recording `EVIDENCE_LOOKBACK_HOURS`. The default is six hours for **new** automatically linked symptoms, not a clinical cutoff. Existing saved links are not silently reclassified when the setting changes. **Do not run `backend/scripts/inject_synthetic_user.py` against an existing database: the legacy importer deletes records before importing.**

Run automated backend checks from `backend` with `python -m pytest -q`. The legacy scripts are not part of the test suite. For the journal integration tests, set `JOURNAL_TEST_MONGO_URI` to a disposable MongoDB instance on loopback. For frontend checks, run `npm run lint`, `npx tsc --noEmit`, and `npm run build` from `frontend`. The automated checks do not replace a benchmark rerun or a live Gemini test.

---

## 🛡️ Ethical Principles & Medical Disclaimer

- **No Medical Diagnosis**: This application does not diagnose medical conditions, irritable bowel syndrome (IBS), or allergies.
- **Pure Observational Statistics**: It computes statistical associations strictly from personal logged events.
- **Honest Uncertainty**: Sparse evidence and ingredients that commonly appear together limit what the app can infer.
- **Optional External Model**: When Gemini is configured, chat may send the question and relevant evidence context to the model provider. Leave the key unset for deterministic offline summaries.
- **Disclaimer**: *Always consult a qualified gastroenterologist, physician, or registered dietitian before undertaking dietary eliminations.*

---
