import { validateLocalReportSnapshot, type LocalReportSnapshot } from "../preview/localReportSnapshot";

/** No identity, credentials, measurements or selected scenario leave the device. */
export async function generateSyntheticAiReport(baseUrl: string, signal: AbortSignal, transport: typeof fetch = fetch): Promise<LocalReportSnapshot> {
  const base = new URL(baseUrl);
  if (!__DEV__ || base.protocol !== "https:" || base.username || base.password || base.search || base.hash || base.pathname.replace(/\/$/, "") !== "/api/v1") throw new Error("Configure a trusted HTTPS API address ending in /api/v1.");
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal.aborted) throw new Error("Cancelled");
  signal.addEventListener("abort", abort);
  const timer = setTimeout(abort, 135000);
  try {
    const response = await transport(`${base.toString().replace(/\/$/, "")}/learner-modelling/demo/synthetic-ai-report`, { method: "POST", credentials: "omit", redirect: "error", signal: controller.signal });
    if (response.status !== 200 || Number(response.headers.get("content-length")) > 100000) throw new Error("Unavailable");
    const raw = await response.text();
    if (raw.length > 100000 || controller.signal.aborted) throw new Error("Unavailable");
    const report = validateLocalReportSnapshot(JSON.parse(raw), "learner");
    if (!report) throw new Error("Invalid response");
    return report;
  } catch { throw new Error("Synthetic AI report unavailable. Check the development server and local Ollama, then retry."); }
  finally { clearTimeout(timer); signal.removeEventListener("abort", abort); }
}
