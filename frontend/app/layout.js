import "./globals.css";

export const metadata = {
  title: "Quick-Commerce Price Compare",
  description: "Compare grocery prices across Blinkit, Zepto, and Instamart",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
