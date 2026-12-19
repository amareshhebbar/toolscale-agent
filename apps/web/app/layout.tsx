import "./globals.css";
import type { ReactNode } from "react";
import Nav from "@/components/Nav";

export const metadata = { title: "ToolScale Agent", description: "Ask once. The right API out of thousands." };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col">
        <Nav />
        <main className="flex-1">{children}</main>
      </body>
    </html>
  );
}
