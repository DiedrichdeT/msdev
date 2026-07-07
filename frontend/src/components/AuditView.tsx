import { useCallback, useEffect, useState } from "react";
import { AuditEvent, api, fmtDateTime } from "../api";

const eventTypes = [
  "pipeline_run",
  "proposal_generated",
  "risk_check",
  "proposal_approved",
  "proposal_rejected",
  "order_submitted",
  "order_filled",
  "order_failed",
];

export default function AuditView() {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [eventType, setEventType] = useState("");
  const [query, setQuery] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setEvents(
        await api.audit({
          event_type: eventType || undefined,
          q: query.trim() || undefined,
          limit: 200,
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [eventType, query]);

  useEffect(() => {
    void load();
    // Alleen bij wijziging van het event-type direct herladen; vrije tekst via knop/Enter.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [eventType]);

  return (
    <div>
      <section className="card">
        <h2>Audit-log</h2>
        <form
          className="filters"
          onSubmit={(e) => {
            e.preventDefault();
            void load();
          }}
        >
          <select value={eventType} onChange={(e) => setEventType(e.target.value)} aria-label="Event-type">
            <option value="">Alle event-types</option>
            {eventTypes.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <input
            type="text"
            placeholder="Zoeken in berichten…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Zoektekst"
          />
          <button type="submit" disabled={loading}>
            {loading && <span className="spinner" aria-hidden="true" />}
            {loading ? "Bezig…" : "Verversen"}
          </button>
        </form>

        {error && <div className="error-box">Fout bij laden: {error}</div>}

        {events === null && !error ? (
          <p className="loading">Audit-log laden…</p>
        ) : events && events.length === 0 ? (
          <p className="empty">Geen events gevonden.</p>
        ) : (
          events && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Tijdstip</th>
                    <th>Type</th>
                    <th>Actor</th>
                    <th>Entiteit</th>
                    <th>Bericht</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((e) => (
                    <tr key={e.id}>
                      <td className="mono" style={{ whiteSpace: "nowrap" }}>
                        {fmtDateTime(e.ts)}
                      </td>
                      <td>
                        <span className="badge badge-gray">{e.event_type}</span>
                      </td>
                      <td className="muted">{e.actor}</td>
                      <td className="muted mono">
                        {e.entity_type ? `${e.entity_type}${e.entity_id ? ` #${e.entity_id}` : ""}` : "—"}
                      </td>
                      <td>{e.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}
      </section>
    </div>
  );
}
