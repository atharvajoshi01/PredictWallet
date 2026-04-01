import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { Sidebar } from "@/components/layout/sidebar";
import { Providers } from "@/components/layout/providers";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "PredictWallet — AI Financial Early Warning System",
  description: "Predicts cash crises 90 days before they hit. Free, private, open source.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} dark h-full antialiased`}
    >
      <body className="min-h-full flex bg-zinc-950 text-zinc-50"><Providers>
        <Sidebar />
        <main className="ml-64 flex-1 min-h-screen">
          <div className="mx-auto max-w-6xl px-8 py-8">
            {children}
          </div>
        </main>
      </Providers></body>
    </html>
  );
}
