import { FormEvent, useEffect, useState } from 'react';
import { request } from './api';

export function PasswordReset({
  token,
  onComplete,
}: {
  token?: string;
  onComplete: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setError('');
    setNotice('');
    if (token && data.get('password') !== data.get('confirmation')) {
      setError('The passwords do not match.');
      return;
    }
    setBusy(true);
    try {
      if (token) {
        await request('/auth/password-reset/complete', 'POST', {
          token,
          password: data.get('password'),
        });
        onComplete();
      } else {
        const result = await request('/auth/password-reset/request', 'POST', {
          email: data.get('email'),
        });
        setNotice(result.message);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="form-wrap" onSubmit={submit} aria-busy={busy}>
      <h2>{token ? 'Choose a new password' : 'Reset your password'}</h2>
      {token ? (
        <>
          <label>
            New password
            <input
              type="password"
              name="password"
              autoComplete="new-password"
              required
              minLength={8}
              maxLength={72}
            />
          </label>
          <label>
            Confirm password
            <input
              type="password"
              name="confirmation"
              autoComplete="new-password"
              required
              minLength={8}
              maxLength={72}
            />
          </label>
        </>
      ) : (
        <label>
          School email
          <input type="email" name="email" autoComplete="username" required />
        </label>
      )}
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {notice && <p role="status">{notice}</p>}
      <button className="primary" disabled={busy}>
        {token ? 'Update password' : 'Send reset link'}
      </button>
    </form>
  );
}

type ReportKind = 'listing' | 'profile' | 'review';
export function ReportForm({ kind, id }: { kind: ReportKind; id: number }) {
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const reason = new FormData(event.currentTarget).get('reason');
    setBusy(true);
    setError('');
    try {
      await request('/reports', 'POST', { kind, target_id: id, reason });
      setSent(true);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="activity-section">
      <summary>Report {kind}</summary>
      {sent ? (
        <p role="status">Report sent for review.</p>
      ) : (
        <form className="activity-form" onSubmit={send}>
          <label>
            Reason
            <textarea name="reason" required minLength={5} maxLength={500} />
          </label>
          <button className="secondary" disabled={busy}>
            Send report
          </button>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </form>
      )}
    </details>
  );
}

type Report = {
  id: number;
  kind: ReportKind;
  description: string;
  reason: string;
};
export function Moderation({ onChange }: { onChange: () => void }) {
  const [reports, setReports] = useState<Report[] | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    request('/moderation/reports')
      .then((rows) => {
        if (active) setReports(rows);
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [refresh]);
  async function resolve(id: number, action: 'dismiss' | 'hide') {
    setPending(true);
    setError('');
    try {
      await request('/moderation/reports/' + id, 'PATCH', { action });
      setReports((rows) => rows?.filter((report) => report.id !== id) ?? null);
      if (action === 'hide') onChange();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <section className="shell activity-section">
      <h1>Moderation queue</h1>
      <button
        className="text-button"
        onClick={() => {
          setError('');
          setRefresh((value) => value + 1);
        }}
      >
        Refresh
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!reports && !error && <p role="status">Loading reports…</p>}
      {reports?.length === 0 && <p>No open reports.</p>}
      {reports?.map((report) => (
        <article className="activity-entry" key={report.id}>
          <h2>{report.description}</h2>
          <p>
            {report.kind} · {report.reason}
          </p>
          <div className="activity-actions">
            <button
              className="secondary"
              disabled={pending}
              onClick={() => resolve(report.id, 'hide')}
            >
              Hide content
            </button>
            <button
              className="text-button"
              disabled={pending}
              onClick={() => resolve(report.id, 'dismiss')}
            >
              Dismiss report
            </button>
          </div>
        </article>
      ))}
    </section>
  );
}
