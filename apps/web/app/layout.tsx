import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "AI-DevOps",
  description: "Run your full DevOps lifecycle with AI agents.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen bg-background text-foreground antialiased">
        {children}
      </body>
    </html>
  );
}
