import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CoopFuturo CRM",
  description: "CRM, dialer and WhatsApp orchestration for CoopFuturo PULSO"
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
