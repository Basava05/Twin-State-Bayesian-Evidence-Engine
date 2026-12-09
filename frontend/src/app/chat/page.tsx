"use client";

import { useState, useSyncExternalStore } from "react";
import { Send, User, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/context/AuthContext";

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
};

const CHAT_HISTORY_KEY = "chatHistory";
const CHAT_HISTORY_EVENT = "chatHistoryChanged";
const INITIAL_MESSAGES: Message[] = [{
  id: "1",
  role: "assistant",
  content: "Hello! I'm your GutDetective. I've been monitoring your logged meals and symptoms. How can I help you today?",
}];

function subscribeToHistory(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(CHAT_HISTORY_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(CHAT_HISTORY_EVENT, onChange);
  };
}

function getHistorySnapshot() {
  return localStorage.getItem(CHAT_HISTORY_KEY);
}

function parseMessages(saved: string | null): Message[] {
  if (!saved) return INITIAL_MESSAGES;
  try {
    const value: unknown = JSON.parse(saved);
    return Array.isArray(value) ? value : INITIAL_MESSAGES;
  } catch {
    return INITIAL_MESSAGES;
  }
}

function appendMessage(message: Message) {
  const messages = [...parseMessages(getHistorySnapshot()), message];
  localStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(messages));
  window.dispatchEvent(new Event(CHAT_HISTORY_EVENT));
}

export default function ChatPage() {
  const history = useSyncExternalStore(subscribeToHistory, getHistorySnapshot, () => null);
  const messages = parseMessages(history);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const { token } = useAuth();

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: input.trim(),
    };

    appendMessage(userMessage);
    setInput("");
    setLoading(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { 
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify({ message: userMessage.content }),
      });

      if (!response.ok) {
        throw new Error("Failed to send message");
      }

      const data = await response.json();
      
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: data.response || "I received your message, but the response was empty.",
      };
      
      appendMessage(assistantMessage);
    } catch (error) {
      console.error(error);
      const errorMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: "Sorry, I'm having trouble connecting to the backend right now.",
      };
      appendMessage(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full glass rounded-2xl overflow-hidden border border-white/10 relative">
      {/* Decorative Glow */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[500px] h-[500px] bg-primary/10 rounded-full blur-[100px] pointer-events-none" />

      {/* Chat Messages */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6 z-10">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={cn(
              "flex gap-4 max-w-3xl",
              msg.role === "user" ? "ml-auto flex-row-reverse" : "mr-auto"
            )}
          >
            <div className={cn(
              "w-10 h-10 rounded-full flex items-center justify-center shrink-0 border",
              msg.role === "user" 
                ? "bg-primary/20 border-primary/50 text-primary-foreground" 
                : "bg-emerald-500/20 border-emerald-500/50 text-emerald-400"
            )}>
              {msg.role === "user" ? <User size={20} /> : <Sparkles size={20} />}
            </div>
            
            <div className={cn(
              "px-5 py-3 rounded-2xl text-sm leading-relaxed",
              msg.role === "user" 
                ? "bg-primary text-primary-foreground rounded-tr-none" 
                : "bg-white/5 border border-white/10 rounded-tl-none backdrop-blur-md text-foreground"
            )}>
              {msg.content}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex gap-4 max-w-3xl mr-auto">
            <div className="w-10 h-10 rounded-full bg-emerald-500/20 border border-emerald-500/50 text-emerald-400 flex items-center justify-center shrink-0">
              <Sparkles size={20} />
            </div>
            <div className="px-5 py-4 rounded-2xl bg-white/5 border border-white/10 rounded-tl-none flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce" />
              <div className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce delay-150" />
              <div className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce delay-300" />
            </div>
          </div>
        )}
      </div>

      {/* Input Area */}
      <div className="p-4 border-t border-white/10 bg-black/20 backdrop-blur-md z-10">
        <form onSubmit={handleSend} className="relative max-w-4xl mx-auto">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your gut health, ingredients, or meals..."
            className="w-full bg-white/5 border border-white/10 rounded-full pl-6 pr-14 py-4 focus:outline-none focus:ring-2 focus:ring-primary/50 transition-all text-sm placeholder:text-muted-foreground text-foreground"
            disabled={loading}
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="absolute right-2 top-1/2 -translate-y-1/2 w-10 h-10 flex items-center justify-center bg-primary hover:bg-primary/90 text-white rounded-full transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Send size={18} className="ml-1" />
          </button>
        </form>
      </div>
    </div>
  );
}
