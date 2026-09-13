"use client";

import React from "react";

export function Footer() {
  const currentYear = new Date().getFullYear();
  
  return (
    <footer className="w-full mt-12 py-6 text-center text-sm text-muted-foreground border-t border-border/50">
      <p>&copy; {currentYear} GutDetective. Empowering your digestive health with AI.</p>
    </footer>
  );
}
