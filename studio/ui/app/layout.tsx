import "./style.css";
export const metadata = { title: "Fuzzle", icons: { icon: "/mark.svg" } };
export default function Root({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
