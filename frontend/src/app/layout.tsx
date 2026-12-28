import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "AI CI/CD Troubleshooting Agent",
  description:
    "Understand and troubleshoot GitHub Actions pipeline failures with AI.",
};

interface RootLayoutProps {
  children: ReactNode;
}

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#0b1120] font-sans text-slate-200">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
