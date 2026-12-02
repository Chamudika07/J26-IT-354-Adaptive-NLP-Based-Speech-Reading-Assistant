import type { LearnerProjection, LiveConnection, ReportingWindow } from "./component4Client";
import { isAwareDate, validateContract } from "./validateContract";
export interface Statement { evidence_ref: string; text: string }
export interface GeneratedReport {
  schema_version: "learner-ai-report-v1"; status: "validated_narrative"; provider: "local-ollama";
  learner_id: string; model: string; generated_at: string; evidence: LearnerProjection;
  approved_request: { schema_version: "report-narrative-v1"; role: "learner"; report_fingerprint: string; approved_statements: Statement[] };
  narrative: { schema_version: "report-narrative-v1"; report_fingerprint: string; statements: Statement[] };
}
export function validGeneratedReport(value: unknown, connection: LiveConnection, window: ReportingWindow): value is GeneratedReport {
  if (!value || typeof value !== "object") return false;
  const r = value as Partial<GeneratedReport>;
  const closed = (v: object, keys: string[]) => JSON.stringify(Object.keys(v).sort()) === JSON.stringify(keys.sort());
  if (!closed(r, ["schema_version", "status", "provider", "learner_id", "model", "generated_at", "evidence", "approved_request", "narrative"])) return false;
  const statements = (v: unknown): v is Statement[] => Array.isArray(v) && v.length > 0 && v.length <= 1024 && v.every(s => s && typeof s === "object" && closed(s, ["evidence_ref", "text"]) && /^e[0-9]{4}$/.test(s.evidence_ref) && typeof s.text === "string" && s.text.length > 0 && s.text.length <= 1000) && new Set(v.map(s => s.evidence_ref)).size === v.length;
  if (connection.role !== "learner" || r.schema_version !== "learner-ai-report-v1" || r.status !== "validated_narrative" || r.provider !== "local-ollama" || r.learner_id !== connection.learnerId || !["qwen3:4b", "qwen3:4b-q4_K_M", "qwen3:4b-q8_0", "qwen3:4b-fp16"].includes(r.model ?? "") || !isAwareDate(r.generated_at) || !validateContract("LearnerProgressProjection", r.evidence)) return false;
  if (r.evidence?.reporting_period.start_at_utc !== window.start_at_utc && Date.parse(r.evidence?.reporting_period.start_at_utc ?? "") !== Date.parse(window.start_at_utc)) return false;
  if (Date.parse(r.evidence?.reporting_period.end_at_utc ?? "") !== Date.parse(window.end_at_utc)) return false;
  const a = r.approved_request, n = r.narrative;
  if (!a || !n || !closed(a, ["schema_version", "role", "report_fingerprint", "approved_statements"]) || !closed(n, ["schema_version", "report_fingerprint", "statements"]) || a.schema_version !== "report-narrative-v1" || n.schema_version !== "report-narrative-v1" || a.role !== "learner" || !/^[0-9a-f]{64}$/.test(a.report_fingerprint) || n.report_fingerprint !== a.report_fingerprint || !statements(a.approved_statements) || !statements(n.statements) || JSON.stringify(n).length > 16000) return false;
  const catalog = (rows: Statement[]) => rows.map(s => JSON.stringify([s.evidence_ref, s.text])).sort();
  return JSON.stringify(catalog(a.approved_statements)) === JSON.stringify(catalog(n.statements));
}
