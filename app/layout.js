import "./globals.css";

export const metadata = {
  title: "Leave Manager",
  description: "Chat with the Leave Manager agent (Gemini + MCP over TiDB)",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
