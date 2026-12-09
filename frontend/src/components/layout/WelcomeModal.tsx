"use client";

import { useAuth } from "@/context/AuthContext";
import { motion, AnimatePresence } from "framer-motion";
import { PartyPopper } from "lucide-react";
import { useEffect } from "react";

export function WelcomeModal() {
  const { user, showWelcome, setShowWelcome } = useAuth();

  useEffect(() => {
    if (showWelcome) {
      const timer = setTimeout(() => {
        setShowWelcome(false);
      }, 4000);
      return () => clearTimeout(timer);
    }
  }, [showWelcome, setShowWelcome]);

  return (
    <AnimatePresence>
      {showWelcome && user && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setShowWelcome(false)}
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.8, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: -20 }}
            transition={{ type: "spring", damping: 25, stiffness: 300 }}
            className="relative w-full max-w-md p-8 overflow-hidden bg-background rounded-3xl border border-white/10 shadow-2xl z-10 text-center"
          >
            <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-primary via-purple-500 to-pink-500" />
            <motion.div
              initial={{ rotate: -20, scale: 0.5 }}
              animate={{ rotate: 0, scale: 1 }}
              transition={{ delay: 0.2, type: "spring" }}
              className="w-16 h-16 mx-auto mb-6 bg-primary/20 rounded-full flex items-center justify-center text-primary"
            >
              <PartyPopper size={32} />
            </motion.div>
            
            <h2 className="text-3xl font-bold mb-3 bg-gradient-to-r from-white to-white/60 bg-clip-text text-transparent">
              Welcome back, {user.full_name.split(' ')[0]}!
            </h2>
            <p className="text-muted-foreground">
              We&apos;re glad to see you. Ready to track your gut health today?
            </p>
            
            <button 
              onClick={() => setShowWelcome(false)}
              className="mt-8 px-6 py-2 bg-white/10 hover:bg-white/20 transition-colors rounded-xl text-sm font-medium text-white"
            >
              Let&apos;s Go
            </button>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
