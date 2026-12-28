import "@fontsource-variable/inter/index.css";
import "./globals.css";

export const metadata = {
  title: "CountCheck • Conferência de recebimento",
  description: "Compare as caixas recebidas com o seu pedido de compra.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>{children}</body>
    </html>
  );
}
