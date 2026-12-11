import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Output Explorer",
  description: "Explore rubric and scoring analysis outputs.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>
        {children}
        <footer className="site-footer"><span>Apples to apples</span><span>Output explorer</span></footer>
      </body>
    </html>
  );
}
