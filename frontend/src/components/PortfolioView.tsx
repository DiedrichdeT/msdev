import { useCallback, useEffect, useState } from "react";
import { Portfolio, WatchlistItem, api, fmtMoney, fmtNumber } from "../api";

export default function PortfolioView() {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [watchlist, setWatchlist] = useState<WatchlistItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pf, wl] = await Promise.all([api.portfolio(), api.watchlist()]);
      setPortfolio(pf);
      setWatchlist(wl);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && portfolio === null) {
    return <p className="loading">Portefeuille laden…</p>;
  }

  return (
    <div>
      {error && <div className="error-box">Fout bij laden: {error}</div>}

      {portfolio && (
        <>
          <div className="stat-row">
            <div className="stat">
              <div className="label">Cash</div>
              <div className="value">{fmtMoney(portfolio.cash, portfolio.currency)}</div>
            </div>
            <div className="stat">
              <div className="label">Totale waarde</div>
              <div className="value">{fmtMoney(portfolio.total_value, portfolio.currency)}</div>
            </div>
            <div className="stat">
              <div className="label">Posities</div>
              <div className="value">{portfolio.positions.length}</div>
            </div>
          </div>

          <section className="card">
            <h2>Posities</h2>
            {portfolio.positions.length === 0 ? (
              <p className="empty">Geen open posities.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Symbool</th>
                      <th>Naam</th>
                      <th>Sector</th>
                      <th className="num">Aantal</th>
                      <th className="num">Gem. kostprijs</th>
                      <th className="num">Laatste koers</th>
                      <th className="num">Marktwaarde</th>
                      <th className="num">Gewicht</th>
                      <th className="num">Ongereal. W/V</th>
                    </tr>
                  </thead>
                  <tbody>
                    {portfolio.positions.map((p) => (
                      <tr key={p.symbol}>
                        <td className="mono">{p.symbol}</td>
                        <td>{p.name}</td>
                        <td className="muted">{p.sector}</td>
                        <td className="num">{fmtNumber(p.quantity, 0)}</td>
                        <td className="num">{fmtMoney(p.avg_cost, portfolio.currency)}</td>
                        <td className="num">{fmtMoney(p.last_price, portfolio.currency)}</td>
                        <td className="num">{fmtMoney(p.market_value, portfolio.currency)}</td>
                        <td className="num">{fmtNumber(p.weight_pct, 1)}%</td>
                        <td className={`num ${p.unrealized_pnl >= 0 ? "pos" : "neg"}`}>
                          {p.unrealized_pnl >= 0 ? "+" : ""}
                          {fmtMoney(p.unrealized_pnl, portfolio.currency)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="card">
            <h2>Sectorverdeling</h2>
            {Object.keys(portfolio.sector_weights).length === 0 ? (
              <p className="empty">Geen sectorgegevens.</p>
            ) : (
              <div>
                {Object.entries(portfolio.sector_weights)
                  .sort(([, a], [, b]) => b - a)
                  .map(([sector, pct]) => (
                    <div className="bar-row" key={sector}>
                      <span className="bar-label" title={sector}>
                        {sector}
                      </span>
                      <div className="bar-track">
                        <div
                          className="bar-fill"
                          style={{ width: `${Math.max(0, Math.min(100, pct))}%` }}
                        />
                      </div>
                      <span className="bar-value">{fmtNumber(pct, 1)}%</span>
                    </div>
                  ))}
              </div>
            )}
          </section>
        </>
      )}

      <section className="card">
        <h2>Watchlist</h2>
        {watchlist === null || watchlist.length === 0 ? (
          <p className="empty">Watchlist is leeg.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Symbool</th>
                  <th>Naam</th>
                  <th>Sector</th>
                  <th>Regio</th>
                  <th className="num">Laatste koers</th>
                </tr>
              </thead>
              <tbody>
                {watchlist.map((w) => (
                  <tr key={w.symbol}>
                    <td className="mono">{w.symbol}</td>
                    <td>{w.name}</td>
                    <td className="muted">{w.sector}</td>
                    <td className="muted">{w.region}</td>
                    <td className="num">{fmtMoney(w.last_price, w.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
