import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PVSP - Personal Video Streaming Platform",
  description: "Your personal video streaming platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
