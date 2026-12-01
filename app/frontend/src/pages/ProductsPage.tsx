import { useState } from "react";
import { postProduct } from "../api/client";
import { useApp } from "../state/AppContext";

type Result = { title: string; body: string } | null;

export function ProductsPage() {
  const { role } = useApp();
  const [result, setResult] = useState<Result>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(title: string, path: string, body: unknown) {
    setBusy(true);
    setError(null);
    try {
      const payload = await postProduct(path, body);
      setResult({ title, body: JSON.stringify(payload, null, 2) });
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="stack">
      <div className="panel stack">
        <h2>Coraium products</h2>
        <p>
          Three workspaces share this platform. The current demo role is <strong>{role}</strong>. Enterprise and
          engineering reports expect a manager. The wellness journey expects an associate. A guest is denied.
        </p>
        <p>These screens are decision support and education. They do not approve suppliers, deploy code, or diagnose.</p>
      </div>
      <div className="grid-2">
        <article className="panel stack">
          <h3>Enterprise evidence</h3>
          <p>Northwind Pantry, Oat Crunch Bar, current supplier policy.</p>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              run("Enterprise report", "/v1/products/enterprise/reports", {
                supplier_id: "sup-northwind",
                sku: "sku-oat-crunch",
                policy_version: 2,
                idempotency_key: "ui-enterprise-report-01",
              })
            }
          >
            Review evidence
          </button>
        </article>
        <article className="panel stack">
          <h3>Engineering review</h3>
          <p>Synthetic ISSUE-14. AutoReview only. Patch execution is not implemented.</p>
          <button type="button" disabled={busy} onClick={() => run("Specification", "/v1/products/engineering/specs", {})}>
            Draft specification
          </button>
        </article>
        <article className="panel stack">
          <h3>Personal wellness</h3>
          <p>Food totals transfer only the allowlisted activity context. Health records stay separate.</p>
          <button
            type="button"
            disabled={busy}
            onClick={() => run("Journey", "/v1/products/personal/journey", { profile_id: "adult-alex" })}
          >
            Food to fitness
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              run("Health evidence", "/v1/products/personal/health", {
                message: "What does public guidance say about adult activity?",
              })
            }
          >
            Public guidance
          </button>
        </article>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {result && (
        <article className="panel stack">
          <h3>{result.title}</h3>
          <pre className="mono">{result.body}</pre>
        </article>
      )}
    </section>
  );
}
