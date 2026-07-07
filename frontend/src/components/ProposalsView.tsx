import { useCallback, useEffect, useState } from "react";
import {
  Proposal,
  ProposalStatus,
  actionLabel,
  api,
  fmtConfidence,
  fmtDateTime,
  fmtMoney,
  fmtNumber,
  statusLabels,
} from "../api";

const badgeClass: Record<ProposalStatus, string> = {
  pending_risk: "badge-amber",
  rejected_risk: "badge-red",
  pending_approval: "badge-blue",
  approved: "badge-green",
  rejected: "badge-gray",
  executed: "badge-green",
  failed: "badge-red",
  noop: "badge-gray",
};

function StatusBadge({ status }: { status: ProposalStatus }) {
  return <span className={`badge ${badgeClass[status] ?? "badge-gray"}`}>{statusLabels[status] ?? status}</span>;
}

interface ActionResult {
  ok: boolean;
  text: string;
}

export default function ProposalsView() {
  const [proposals, setProposals] = useState<Proposal[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [results, setResults] = useState<Record<number, ActionResult>>({});

  const load = useCallback(async () => {
    setError(null);
    try {
      setProposals(await api.proposals());
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function approve(p: Proposal) {
    const ok = window.confirm(
      `Voorstel goedkeuren en direct uitvoeren?\n\n${actionLabel(p.action)} ${p.quantity} × ${p.symbol}` +
        (p.reference_price != null ? ` (referentie ${fmtNumber(p.reference_price)})` : ""),
    );
    if (!ok) return;
    setBusyId(p.id);
    try {
      const res = await api.approve(p.id);
      const fill = res.fill_price != null ? `, fill-prijs ${fmtNumber(res.fill_price)}` : "";
      const detail = res.detail ? ` — ${res.detail}` : "";
      setResults((r) => ({
        ...r,
        [p.id]: { ok: true, text: `Goedgekeurd. Orderstatus: ${res.order_status}${fill}${detail}` },
      }));
    } catch (e) {
      setResults((r) => ({ ...r, [p.id]: { ok: false, text: `Goedkeuren mislukt: ${(e as Error).message}` } }));
    } finally {
      setBusyId(null);
      void load();
    }
  }

  async function reject(p: Proposal) {
    const ok = window.confirm(`Voorstel afwijzen?\n\n${actionLabel(p.action)} ${p.quantity} × ${p.symbol}`);
    if (!ok) return;
    setBusyId(p.id);
    try {
      const res = await api.reject(p.id);
      setResults((r) => ({
        ...r,
        [p.id]: { ok: true, text: `Voorstel afgewezen (status: ${statusLabels[res.status] ?? res.status}).` },
      }));
    } catch (e) {
      setResults((r) => ({ ...r, [p.id]: { ok: false, text: `Afwijzen mislukt: ${(e as Error).message}` } }));
    } finally {
      setBusyId(null);
      void load();
    }
  }

  if (proposals === null && error === null) {
    return <p className="loading">Voorstellen laden…</p>;
  }

  const pending = (proposals ?? []).filter((p) => p.status === "pending_approval");
  const others = (proposals ?? []).filter((p) => p.status !== "pending_approval");

  return (
    <div>
      {error && <div className="error-box">Fout bij laden: {error}</div>}

      <section className="card">
        <h2>Wachten op jouw goedkeuring ({pending.length})</h2>
        {pending.length === 0 && <p className="empty">Geen voorstellen die op goedkeuring wachten.</p>}
        {pending.map((p) => {
          const result = results[p.id];
          return (
            <article className="proposal pending" key={p.id}>
              <div className="proposal-head">
                <span className="symbol mono">{p.symbol}</span>
                <StatusBadge status={p.status} />
                <span className="muted">#{p.id}</span>
              </div>
              <div className="proposal-meta">
                <span>
                  Actie: <b>{actionLabel(p.action)}</b>
                </span>
                <span>
                  Aantal: <b>{fmtNumber(p.quantity, 0)}</b>
                </span>
                <span>
                  Referentieprijs: <b>{p.reference_price != null ? fmtMoney(p.reference_price) : "—"}</b>
                </span>
                <span>
                  Vertrouwen: <b>{fmtConfidence(p.confidence)}</b>
                </span>
                <span>
                  Horizon: <b>{p.time_horizon ?? "—"}</b>
                </span>
                <span className="muted">Aangemaakt: {fmtDateTime(p.created_at)}</span>
                {p.model && <span className="muted">Model: {p.model}</span>}
              </div>
              {p.rationale && (
                <div className="proposal-text">
                  <span className="label">Onderbouwing</span>
                  {p.rationale}
                </div>
              )}
              {p.risk_notes && (
                <div className="proposal-text">
                  <span className="label">Risico-opmerkingen</span>
                  {p.risk_notes}
                </div>
              )}
              <div className="proposal-actions">
                <button className="approve" disabled={busyId !== null} onClick={() => void approve(p)}>
                  {busyId === p.id && <span className="spinner" aria-hidden="true" />}
                  Goedkeuren
                </button>
                <button className="reject" disabled={busyId !== null} onClick={() => void reject(p)}>
                  Afwijzen
                </button>
              </div>
              {result && <div className={`action-result ${result.ok ? "ok" : "err"}`}>{result.text}</div>}
            </article>
          );
        })}
      </section>

      <section className="card">
        <h2>Recente voorstellen</h2>
        {others.length === 0 && <p className="empty">Geen andere voorstellen.</p>}
        {others.map((p) => {
          const result = results[p.id];
          return (
            <article className="proposal" key={p.id}>
              <div className="proposal-head">
                <span className="symbol mono">{p.symbol}</span>
                <StatusBadge status={p.status} />
                <span className="muted">#{p.id}</span>
              </div>
              <div className="proposal-meta">
                <span>
                  Actie: <b>{actionLabel(p.action)}</b>
                </span>
                <span>
                  Aantal: <b>{fmtNumber(p.quantity, 0)}</b>
                </span>
                <span>
                  Referentieprijs: <b>{p.reference_price != null ? fmtMoney(p.reference_price) : "—"}</b>
                </span>
                <span>
                  Vertrouwen: <b>{fmtConfidence(p.confidence)}</b>
                </span>
                <span className="muted">Aangemaakt: {fmtDateTime(p.created_at)}</span>
                {p.decided_at && <span className="muted">Besloten: {fmtDateTime(p.decided_at)}</span>}
                {p.executed_at && <span className="muted">Uitgevoerd: {fmtDateTime(p.executed_at)}</span>}
              </div>
              {p.rationale && (
                <div className="proposal-text">
                  <span className="label">Onderbouwing</span>
                  {p.rationale}
                </div>
              )}
              {p.status === "rejected_risk" && p.risk_notes && (
                <div className="proposal-text">
                  <span className="label">Reden risicocheck</span>
                  {p.risk_notes}
                </div>
              )}
              {p.status !== "rejected_risk" && p.risk_notes && (
                <div className="proposal-text">
                  <span className="label">Risico-opmerkingen</span>
                  {p.risk_notes}
                </div>
              )}
              {result && <div className={`action-result ${result.ok ? "ok" : "err"}`}>{result.text}</div>}
            </article>
          );
        })}
      </section>
    </div>
  );
}
