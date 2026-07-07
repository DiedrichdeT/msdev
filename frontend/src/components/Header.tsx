import { useEffect, useState } from "react";
import { AdminStatus, api } from "../api";

type RunKind = "pipeline" | "analysis" | null;

export default function Header() {
  const [status, setStatus] = useState<AdminStatus | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [running, setRunning] = useState<RunKind>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [messageIsError, setMessageIsError] = useState(false);

  useEffect(() => {
    api
      .adminStatus()
      .then((s) => setStatus(s))
      .catch((e: Error) => setStatusError(e.message));
  }, []);

  async function run(kind: Exclude<RunKind, null>) {
    const label = kind === "pipeline" ? "Data verversen" : "Analyse draaien";
    setRunning(kind);
    setMessage(`${label} gestart, dit kan 1 tot 10 minuten duren…`);
    setMessageIsError(false);
    try {
      const stats = kind === "pipeline" ? await api.runPipeline() : await api.runAnalysis();
      setMessage(`${label} voltooid: ${JSON.stringify(stats)}`);
      setMessageIsError(false);
    } catch (e) {
      setMessage(`${label} mislukt: ${(e as Error).message}`);
      setMessageIsError(true);
    } finally {
      setRunning(null);
    }
  }

  const mode = status?.trading_mode ?? null;
  const modeOk = mode !== null && mode.toLowerCase() === "paper" && !status?.trading_mode_error;

  return (
    <header className="header">
      <h1>AI Trading-adviseur</h1>

      {status === null && statusError === null && (
        <span className="badge badge-gray">status laden…</span>
      )}
      {statusError !== null && (
        <span className="badge badge-red" title={statusError}>
          STATUS ONBEKEND
        </span>
      )}
      {status !== null && (
        <>
          <span
            className={`badge ${modeOk ? "badge-green" : "badge-red"}`}
            title={status.trading_mode_error ?? undefined}
          >
            {mode ? mode.toUpperCase() : "?"}
          </span>
          <span className="header-meta">
            broker: <b>{status.broker_backend}</b>
          </span>
          {status.trading_mode_error && (
            <span className="header-meta neg">{status.trading_mode_error}</span>
          )}
        </>
      )}

      <span className="spacer" />

      <button
        className="primary"
        disabled={running !== null}
        onClick={() => run("pipeline")}
      >
        {running === "pipeline" && <span className="spinner" aria-hidden="true" />}
        {running === "pipeline" ? "Bezig met verversen…" : "Data verversen"}
      </button>
      <button
        className="primary"
        disabled={running !== null}
        onClick={() => run("analysis")}
      >
        {running === "analysis" && <span className="spinner" aria-hidden="true" />}
        {running === "analysis" ? "Analyse loopt…" : "Analyse draaien"}
      </button>

      {message && (
        <div className={`header-msg${messageIsError ? " error" : ""}`}>{message}</div>
      )}
    </header>
  );
}
