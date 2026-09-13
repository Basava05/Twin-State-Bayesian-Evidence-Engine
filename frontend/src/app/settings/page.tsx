"use client";

import { useState } from "react";
import { Save, User, Bell, Database, Check } from "lucide-react";

import { useAuth } from "@/context/AuthContext";
import { useEffect } from "react";

export default function SettingsPage() {
  const { user, token, updateUser, logout } = useAuth();
  const [activeTab, setActiveTab] = useState("profile");
  const [isSaving, setIsSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [diet, setDiet] = useState("none");
  const [error, setError] = useState("");

  useEffect(() => {
    if (user) {
      const parts = user.full_name.split(" ");
      setFirstName(parts[0] || "");
      setLastName(parts.slice(1).join(" ") || "");
      setEmail(user.email);
      setDiet(user.profile?.diet_type || "none");
    }
  }, [user]);

  const handleSave = async () => {
    if (!token) return;
    setIsSaving(true);
    setError("");
    
    try {
      const res = await fetch("http://localhost:8000/api/users/me", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          full_name: `${firstName} ${lastName}`.trim(),
          email: email,
          profile: { diet_type: diet }
        })
      });
      
      if (res.ok) {
        const data = await res.json();
        updateUser(data);
        setSaved(true);
        setTimeout(() => setSaved(false), 3000);
      } else {
        const err = await res.json();
        setError(err.detail || "Failed to update profile");
      }
    } catch (e) {
      setError("An error occurred");
    } finally {
      setIsSaving(false);
    }
  };

  const handleExport = async () => {
    if (!token) return;
    try {
      const res = await fetch("http://localhost:8000/api/users/export", {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = "my_data.json";
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
      } else {
        alert("Failed to export data.");
      }
    } catch (e) {
      alert("Error exporting data.");
    }
  };

  const handleDeleteAccount = async () => {
    if (!token) return;
    if (!confirm("Are you absolutely sure you want to delete your account? This action cannot be undone and ALL your data will be permanently deleted.")) {
      return;
    }
    try {
      const res = await fetch("http://localhost:8000/api/users/delete-account", {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        alert("Your account and all associated data have been permanently deleted.");
        logout();
      } else {
        alert("Failed to delete account.");
      }
    } catch (e) {
      alert("Error deleting account.");
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div className="glass p-8 rounded-2xl border border-white/10">
        <h1 className="text-3xl font-bold mb-2">Settings</h1>
        <p className="text-muted-foreground">Manage your account and app preferences.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
        {/* Settings Navigation */}
        <div className="md:col-span-1 space-y-2">
          <button 
            onClick={() => setActiveTab("profile")}
            className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-colors ${activeTab === "profile" ? "bg-white/10 text-white" : "text-muted-foreground hover:bg-white/5 hover:text-white"}`}
          >
            <User size={18} /> Profile
          </button>
          <button 
            onClick={() => setActiveTab("notifications")}
            className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-colors ${activeTab === "notifications" ? "bg-white/10 text-white" : "text-muted-foreground hover:bg-white/5 hover:text-white"}`}
          >
            <Bell size={18} /> Notifications
          </button>
          <button 
            onClick={() => setActiveTab("privacy")}
            className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-colors ${activeTab === "privacy" ? "bg-white/10 text-white" : "text-muted-foreground hover:bg-white/5 hover:text-white"}`}
          >
            <Database size={18} /> Data & Privacy
          </button>
        </div>

        {/* Settings Content */}
        <div className="md:col-span-3 glass p-8 rounded-2xl border border-white/10 space-y-6">
          {activeTab === "profile" && (
            <>
              <h2 className="text-xl font-bold border-b border-white/10 pb-4">Profile Settings</h2>
              
              {error && (
                <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 rounded-lg text-sm mt-4">
                  {error}
                </div>
              )}
              
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-muted-foreground mb-2">First Name</label>
                    <input 
                      type="text" 
                      value={firstName}
                      onChange={(e) => setFirstName(e.target.value)}
                      className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-muted-foreground mb-2">Last Name</label>
                    <input 
                      type="text" 
                      value={lastName}
                      onChange={(e) => setLastName(e.target.value)}
                      className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-muted-foreground mb-2">Email Address</label>
                  <input 
                    type="email" 
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors"
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-muted-foreground mb-2">Dietary Restrictions</label>
                  <select 
                    value={diet}
                    onChange={(e) => setDiet(e.target.value)}
                    className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-primary/50 text-foreground transition-colors appearance-none"
                  >
                    <option value="none">None</option>
                    <option value="vegetarian">Vegetarian</option>
                    <option value="vegan">Vegan</option>
                    <option value="gluten-free">Gluten-Free</option>
                    <option value="dairy-free">Dairy-Free</option>
                  </select>
                </div>
              </div>
            </>
          )}

          {activeTab === "notifications" && (
            <>
              <h2 className="text-xl font-bold border-b border-white/10 pb-4">Notification Preferences</h2>
              <div className="space-y-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-medium">Daily Reminders</h4>
                    <p className="text-sm text-muted-foreground">Get reminded to log your meals and symptoms.</p>
                  </div>
                  <input type="checkbox" defaultChecked className="w-5 h-5 accent-primary" />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-medium">AI Insights Alerts</h4>
                    <p className="text-sm text-muted-foreground">Receive a notification when AI finds a new pattern.</p>
                  </div>
                  <input type="checkbox" defaultChecked className="w-5 h-5 accent-primary" />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-medium">Email Digest</h4>
                    <p className="text-sm text-muted-foreground">Receive a weekly summary of your gut health.</p>
                  </div>
                  <input type="checkbox" className="w-5 h-5 accent-primary" />
                </div>
              </div>
            </>
          )}

          {activeTab === "privacy" && (
            <>
              <h2 className="text-xl font-bold border-b border-white/10 pb-4">Data & Privacy</h2>
              <div className="space-y-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-medium">Twin-State AI Processing</h4>
                    <p className="text-sm text-muted-foreground">Allow the Twin-State engine to securely analyze your data locally.</p>
                  </div>
                  <input type="checkbox" defaultChecked className="w-5 h-5 accent-primary" />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-medium">Anonymous Analytics</h4>
                    <p className="text-sm text-muted-foreground">Share anonymous usage data to help us improve the app.</p>
                  </div>
                  <input type="checkbox" className="w-5 h-5 accent-primary" />
                </div>
                
                <div className="pt-4 border-t border-white/10 flex items-center justify-between">
                  <button 
                    onClick={handleExport}
                    className="text-primary hover:text-primary/80 font-medium text-sm transition-colors"
                  >
                    Export My Data (JSON)
                  </button>
                  <button 
                    onClick={handleDeleteAccount}
                    className="text-rose-400 hover:text-rose-300 font-medium text-sm transition-colors"
                  >
                    Delete All My Data
                  </button>
                </div>
              </div>
            </>
          )}

          <div className="pt-4 flex justify-end">
            <button 
              onClick={handleSave}
              disabled={isSaving}
              className={`px-6 py-3 rounded-xl font-medium transition-colors flex items-center gap-2 shadow-lg disabled:opacity-80 ${saved ? "bg-emerald-500 text-white shadow-emerald-500/20" : "bg-primary hover:bg-primary/90 text-white shadow-primary/20"}`}
            >
              {isSaving ? (
                "Saving..."
              ) : saved ? (
                <><Check size={18} /> Saved!</>
              ) : (
                <><Save size={18} /> Save Changes</>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
