import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Award, CheckCircle2, Download, History, LayoutDashboard,
  Loader2, Plus, RefreshCw, ShieldCheck, Sparkles, Trash2, Upload, XCircle,
} from "lucide-react";
import "./index.css";

const configuredApiBase = import.meta.env.VITE_API_BASE_URL;
const API_BASE = (
  configuredApiBase ||
  (import.meta.env.PROD
    ? "https://certiflow-platform.vercel.app"
    : "http://127.0.0.1:8000")
).replace(/\/$/, "");

async function responseJson(response) {
  const body = await response.text();
  try {
    return body ? JSON.parse(body) : {};
  } catch {
    const preview = body.replace(/\s+/g, " ").slice(0, 100);
    throw new Error(
      `The API returned a non-JSON response (HTTP ${response.status}). ${preview || "Check that the backend is deployed and reachable."}`
    );
  }
}

const emptyRecipient = () => ({ name: "", email: "", course_name: "" });

function App() {
  const [page, setPage] = useState("generate");
  const [theme, setTheme] = useState("dark");
  const [eventName, setEventName] = useState("");
  const [issuerName, setIssuerName] = useState("");
  const [organizationName, setOrganizationName] = useState("");
  const [issueDate, setIssueDate] = useState("");
  const [template, setTemplate] = useState("modern_professional");
  const [orientation, setOrientation] = useState("landscape");
  const [recipients, setRecipients] = useState([emptyRecipient()]);
  const [job, setJob] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [verifyId, setVerifyId] = useState("");
  const [verification, setVerification] = useState(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const loadJobs = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs`);
      if (response.ok) setJobs(await responseJson(response));
      else setError(`Could not load jobs (HTTP ${response.status}).`);
    } catch (err) {
      setJobs([]);
      setError(err.message);
    }
  };

  useEffect(() => { loadJobs(); }, []);

  useEffect(() => {
    if (!job?.job_id) return;
    const pending = job.status === "pending" || job.status === "processing";
    if (!pending) return;
    const timer = setTimeout(async () => {
      try {
        const response = await fetch(`${API_BASE}/api/v1/jobs/${job.job_id}`);
        if (response.ok) setJob(await responseJson(response));
        else setError(`Could not refresh job status (HTTP ${response.status}).`);
        loadJobs();
      } catch (err) {
        setError(err.message);
      }
    }, 900);
    return () => clearTimeout(timer);
  }, [job]);

  const canSubmit = eventName.trim() && issuerName.trim() &&
    recipients.every((recipient) => recipient.name.trim() && recipient.email.trim() && recipient.course_name.trim());

  const submitJob = async (event) => {
    event.preventDefault();
    if (!canSubmit) return;
    setSubmitting(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          event_name: eventName,
          issuer_name: issuerName,
          organization_name: organizationName || null,
          issue_date: issueDate || null,
          template_name: template,
          orientation,
          recipients,
        }),
      });
      const data = await responseJson(response);
      if (!response.ok) throw new Error(Array.isArray(data.detail) ? data.detail[0].msg : data.detail || "Unable to create job");
      setJob(data);
      setToast("Certificate job created");
      loadJobs();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const uploadRecipients = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await fetch(`${API_BASE}/api/v1/validate-import`, { method: "POST", body: form });
      const data = await responseJson(response);
      if (!response.ok) throw new Error(data.detail || "Import failed");
      setRecipients(data.valid.length ? data.valid : [emptyRecipient()]);
      setToast(`${data.valid.length} valid, ${data.invalid.length} invalid, ${data.duplicates.length} duplicate`);
    } catch (err) {
      setError(err.message);
    }
  };

  const verify = async (event) => {
    event.preventDefault();
    setVerification(null);
    try {
      const response = await fetch(`${API_BASE}/api/v1/verify/${encodeURIComponent(verifyId.trim())}`);
      setVerification(await responseJson(response));
    } catch {
      setVerification({ valid: false, status: "invalid" });
    }
  };

  const deleteJob = async (id) => {
    if (!window.confirm("Delete this job and its generated files?")) return;
    await fetch(`${API_BASE}/api/v1/jobs/${id}`, { method: "DELETE" });
    setToast("Job deleted");
    loadJobs();
  };

  const totals = useMemo(() => ({
    jobs: jobs.length,
    success: jobs.reduce((sum, item) => sum + item.success_count, 0),
    failed: jobs.reduce((sum, item) => sum + item.failure_count, 0),
  }), [jobs]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <button className="brand" onClick={() => setPage("dashboard")}>
          <span className="brand-mark"><Award size={20} /></span>
          <span>CERTIFLOW</span>
        </button>
        <nav>
          <NavButton active={page === "dashboard"} icon={<LayoutDashboard size={18} />} label="Dashboard" onClick={() => setPage("dashboard")} />
          <NavButton active={page === "generate"} icon={<Sparkles size={18} />} label="Generate" onClick={() => setPage("generate")} />
          <NavButton active={page === "history"} icon={<History size={18} />} label="Job history" onClick={() => setPage("history")} />
          <NavButton active={page === "verify"} icon={<ShieldCheck size={18} />} label="Verify" onClick={() => setPage("verify")} />
        </nav>
        <button className="theme-toggle" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
          {theme === "dark" ? "Light" : "Dark"} theme
        </button>
      </aside>

      <main className="content">
        {toast && <div className="toast" role="status" onClick={() => setToast("")}>{toast}<XCircle size={16} /></div>}
        {error && <div className="error-banner" role="alert">{error}<button onClick={() => setError("")}><XCircle size={16} /></button></div>}

        {page === "dashboard" && (
          <section>
            <PageHeading eyebrow="Overview" title="Certificate dashboard" />
            <div className="metric-grid">
              <Metric label="Total jobs" value={totals.jobs} />
              <Metric label="Certificates generated" value={totals.success} />
              <Metric label="Failed generations" value={totals.failed} />
            </div>
            <div className="panel">
              <div className="panel-heading"><div><h2>Recent jobs</h2><p>Latest certificate generation activity</p></div><button className="btn-primary" onClick={() => setPage("generate")}><Plus size={16} /> New job</button></div>
              <JobTable jobs={jobs.slice(0, 8)} apiBase={API_BASE} onDelete={deleteJob} />
            </div>
          </section>
        )}

        {page === "generate" && (
          <section>
            <PageHeading eyebrow="Generation workspace" title="Create professional certificates" />
            <div className="generate-grid">
              <div className="panel form-panel">
                <form onSubmit={submitJob}>
                  <StepLabel number="1" title="Event details" />
                  <div className="field-grid">
                    <Field label="Event name"><input value={eventName} onChange={(e) => setEventName(e.target.value)} placeholder="AI Workshop 2026" /></Field>
                    <Field label="Issuer name"><input value={issuerName} onChange={(e) => setIssuerName(e.target.value)} placeholder="Your organization" /></Field>
                    <Field label="Organization (optional)"><input value={organizationName} onChange={(e) => setOrganizationName(e.target.value)} placeholder="Organization name" /></Field>
                    <Field label="Issue date (optional)"><input type="date" value={issueDate} onChange={(e) => setIssueDate(e.target.value)} /></Field>
                  </div>
                  <StepLabel number="2" title="Recipients" />
                  <label className="upload-box"><Upload size={18} /><span>Import CSV or XLSX</span><input type="file" accept=".csv,.xlsx" onChange={uploadRecipients} /></label>
                  <div className="recipient-list">
                    {recipients.map((recipient, index) => (
                      <div className="recipient-row" key={index}>
                        {["name", "email", "course_name"].map((field) => (
                          <input key={field} type={field === "email" ? "email" : "text"} placeholder={field === "course_name" ? "Course" : field === "name" ? "Full name" : "Email"}
                            value={recipient[field]} onChange={(e) => setRecipients((current) => current.map((item, i) => i === index ? { ...item, [field]: e.target.value } : item))} />
                        ))}
                        {recipients.length > 1 && <button type="button" className="icon-button" aria-label="Remove recipient" onClick={() => setRecipients((current) => current.filter((_, i) => i !== index))}><Trash2 size={16} /></button>}
                      </div>
                    ))}
                  </div>
                  <button type="button" className="text-button" onClick={() => setRecipients((current) => [...current, emptyRecipient()])}><Plus size={15} /> Add recipient</button>
                  <StepLabel number="3" title="Template" />
                  <div className="template-grid">
                    {[
                      ["modern_professional", "Modern Professional", "Blue"],
                      ["elegant_gold", "Elegant Gold", "Gold"],
                      ["minimal_academic", "Minimal Academic", "Neutral"],
                    ].map(([value, label, color]) => (
                      <button type="button" key={value} className={`template-card ${template === value ? "selected" : ""}`} onClick={() => setTemplate(value)}>
                        <span className={`template-preview ${value}`}><Award size={26} /></span><strong>{label}</strong><small>{color}</small>
                      </button>
                    ))}
                  </div>
                  <label className="orientation"><span>Orientation</span><select value={orientation} onChange={(e) => setOrientation(e.target.value)}><option value="landscape">Landscape</option><option value="portrait">Portrait</option></select></label>
                  <button className="btn-primary submit-button" disabled={!canSubmit || submitting}>
                    {submitting ? <><Loader2 className="spin" size={17} /> Creating job</> : <><Sparkles size={17} /> Generate certificates</>}
                  </button>
                </form>
              </div>
              <div className="panel status-panel">
                <div className="panel-heading"><div><h2>Generation status</h2><p>{job ? `Job #${job.job_id}` : "No active job"}</p></div></div>
                {job ? (
                  <>
                    <div className="progress-label"><span>{job.status?.replaceAll("_", " ")}</span><strong>{job.progress_percent || 0}%</strong></div>
                    <div className="progress"><span style={{ width: `${job.progress_percent || 0}%` }} /></div>
                    <div className="metric-grid small">
                      <Metric label="Total" value={job.total_count} />
                      <Metric label="Success" value={job.success_count} />
                      <Metric label="Failed" value={job.failure_count} />
                    </div>
                    {job.status === "completed" || job.status === "completed_with_errors" ? (
                      <a className="btn-primary w-full" href={`${API_BASE}/api/v1/jobs/${job.job_id}/download`}><Download size={16} /> Download ZIP</a>
                    ) : null}
                    <div className="certificate-list">
                      {(job.certificates || []).map((certificate) => (
                        <div className="certificate-row" key={certificate.id}>
                          {certificate.certificate_status === "completed" ? <CheckCircle2 size={17} className="success" /> : <XCircle size={17} className="failed" />}
                          <div><strong>{certificate.recipient_name}</strong><small>{certificate.course_name}</small></div>
                          {certificate.certificate_status === "completed" && <a href={`${API_BASE}/api/v1/certificates/${certificate.id}/download`} aria-label={`Download ${certificate.recipient_name}`}><Download size={16} /></a>}
                        </div>
                      ))}
                    </div>
                  </>
                ) : <div className="empty-state"><Sparkles size={28} /><p>Submit recipients to start generation.</p></div>}
              </div>
            </div>
          </section>
        )}

        {page === "history" && (
          <section>
            <PageHeading eyebrow="Management" title="Job history" />
            <div className="panel"><JobTable jobs={jobs} apiBase={API_BASE} onDelete={deleteJob} /></div>
          </section>
        )}

        {page === "verify" && (
          <section className="verify-page">
            <PageHeading eyebrow="Public verification" title="Verify a certificate" />
            <div className="panel verify-panel">
              <form onSubmit={verify}><Field label="Certificate verification ID"><input value={verifyId} onChange={(e) => setVerifyId(e.target.value)} placeholder="Enter certificate ID" /></Field><button className="btn-primary" disabled={!verifyId.trim()}><ShieldCheck size={17} /> Verify certificate</button></form>
              {verification && (
                <div className={`verification-result ${verification.valid ? "valid" : "invalid"}`}>
                  {verification.valid ? <CheckCircle2 size={42} /> : <XCircle size={42} />}
                  <h2>{verification.valid ? "Certificate verified" : verification.status === "revoked" ? "Certificate revoked" : "Certificate not found"}</h2>
                  {verification.valid && <div className="verification-details"><strong>{verification.recipient_name}</strong><span>{verification.course_name}</span><span>{verification.event_name}</span><span>{verification.issuer_name} · {verification.issue_date}</span></div>}
                </div>
              )}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

function NavButton({ active, icon, label, onClick }) {
  return <button className={active ? "nav-button active" : "nav-button"} onClick={onClick}>{icon}<span>{label}</span></button>;
}
function PageHeading({ eyebrow, title }) {
  return <header className="page-heading"><p>{eyebrow}</p><h1>{title}</h1></header>;
}
function Field({ label, children }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}
function StepLabel({ number, title }) {
  return <div className="step-label"><span>{number}</span><strong>{title}</strong></div>;
}
function Metric({ label, value }) {
  return <div className="metric"><span>{label}</span><strong>{value ?? 0}</strong></div>;
}
function JobTable({ jobs, apiBase, onDelete }) {
  if (!jobs.length) return <div className="empty-state"><History size={28} /><p>No generation jobs yet.</p></div>;
  return <div className="table-wrap"><table><thead><tr><th>Job</th><th>Event</th><th>Recipients</th><th>Success</th><th>Failed</th><th>Status</th><th>Actions</th></tr></thead><tbody>{jobs.map((job) => (
    <tr key={job.job_id}><td>#{job.job_id}</td><td>{job.event_name}</td><td>{job.total_count}</td><td>{job.success_count}</td><td>{job.failure_count}</td><td><span className={`status ${job.status}`}>{job.status.replaceAll("_", " ")}</span></td><td className="actions">{(job.status === "completed" || job.status === "completed_with_errors") && <a href={`${apiBase}/api/v1/jobs/${job.job_id}/download`} aria-label="Download ZIP"><Download size={16} /></a>}<button onClick={() => onDelete(job.job_id)} aria-label="Delete job"><Trash2 size={16} /></button></td></tr>
  ))}</tbody></table></div>;
}

createRoot(document.getElementById("root")).render(<React.StrictMode><App /></React.StrictMode>);
