import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "模块一工作台",
  description: "专利检索与可专利性分析模块 MVP",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
