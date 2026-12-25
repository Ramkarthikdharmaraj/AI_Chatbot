import type { Metadata } from "next";
import AppShell from "@/components/AppShell";
import { AuthProvider } from "@/components/AuthProvider";
import "./style.css";

export const metadata: Metadata = { title: "Lumio — Document Intelligence", description: "Grounded answers and insights from your technical documents" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" data-scroll-behavior="smooth"><body><AuthProvider><AppShell>{children}</AppShell></AuthProvider></body></html>;
}
