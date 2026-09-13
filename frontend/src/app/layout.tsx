import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";
import { Footer } from "@/components/layout/Footer";
import { AuthProvider } from "@/context/AuthContext";
import { WelcomeModal } from "@/components/layout/WelcomeModal";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "GutDetective",
  description: "Track meals and gut health with an AI-powered evidence engine.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`dark ${inter.variable} antialiased h-full`}>
      <body className="h-full flex flex-col text-foreground bg-background overflow-hidden">
        <AuthProvider>
          <WelcomeModal />
          <div className="flex-1 flex overflow-hidden">
            <Sidebar />
            <div className="flex-1 flex flex-col overflow-hidden relative">
              <Topbar />
              <main className="flex-1 overflow-y-auto p-4 md:p-8 relative z-0 flex flex-col">
                <div className="flex-1">
                  {children}
                </div>
                <Footer />
              </main>
            </div>
          </div>
        </AuthProvider>
      </body>
    </html>
  );
}
