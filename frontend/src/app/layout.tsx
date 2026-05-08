import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { QueryProvider } from "@/components/providers/QueryProvider";
import { ThemeProvider } from "@/components/providers/ThemeProvider";
import { Toaster } from "react-hot-toast";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "XAUUSD Signal Platform | Professional Gold Trading Research",
  description:
    "AI-powered XAUUSD day trading signal research platform with transparent analytics, risk management, and paper trading. For research and educational purposes only.",
  keywords: ["gold trading", "XAUUSD", "trading signals", "algorithmic trading", "paper trading"],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className={inter.className}>
        <ThemeProvider>
          <QueryProvider>
            {children}
            <Toaster
              position="top-right"
              toastOptions={{
                style: {
                  background: "hsl(224 71% 6%)",
                  color: "hsl(213 31% 91%)",
                  border: "1px solid hsl(216 34% 17%)",
                },
                duration: 4000,
              }}
            />
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
