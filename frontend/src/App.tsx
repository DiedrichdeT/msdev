import { useState } from "react";
import Header from "./components/Header";
import PortfolioView from "./components/PortfolioView";
import ProposalsView from "./components/ProposalsView";
import AuditView from "./components/AuditView";

type Tab = "portefeuille" | "voorstellen" | "historie";

const tabs: { id: Tab; label: string }[] = [
  { id: "portefeuille", label: "Portefeuille" },
  { id: "voorstellen", label: "Voorstellen" },
  { id: "historie", label: "Historie" },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("portefeuille");

  return (
    <div className="app">
      <Header />
      <nav className="tabs" aria-label="Hoofdnavigatie">
        {tabs.map((t) => (
          <button
            key={t.id}
            className={tab === t.id ? "active" : ""}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </nav>
      {tab === "portefeuille" && <PortfolioView />}
      {tab === "voorstellen" && <ProposalsView />}
      {tab === "historie" && <AuditView />}
    </div>
  );
}
