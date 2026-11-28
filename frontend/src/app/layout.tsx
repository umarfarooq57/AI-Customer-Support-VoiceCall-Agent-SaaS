import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Inbound Voice Agent — Automate · Qualify · Book · Grow",
  description:
    "Turn incoming calls into qualified leads and booked appointments — automatically. " +
    "AI-powered inbound voice agent for Real Estate, Healthcare, Home Services, Medspa & Clinics, and Agencies.",
  keywords: [
    "inbound voice agent",
    "AI voice agent",
    "appointment booking",
    "lead qualification",
    "real estate AI",
    "healthcare AI",
    "home services automation",
  ],
};

import AppLayout from "@/components/AppLayout";

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <AppLayout>{children}</AppLayout>
      </body>
    </html>
  );
}
