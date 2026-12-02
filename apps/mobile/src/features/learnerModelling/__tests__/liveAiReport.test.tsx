import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { Platform } from "react-native";
import { LiveAiReport } from "../components/LiveAiReport";
import { DashboardModeBoundary } from "../components/DashboardModeBoundary";
import { LearnerReadingReportView } from "../components/LearnerReadingReportView";
import { createComponent4Client, type LiveConnection, type ReportingWindow } from "../data/component4Client";
import { validGeneratedReport, type GeneratedReport } from "../data/generatedReport";
import { buildGeneratedAiReportHtml, escapeHtml } from "../export/localAiPdf";
import * as browser from "../export/browserAiPdf";
import fixtures from "./liveProjectionFixtures.json";
import * as Print from "expo-print";
import * as Sharing from "expo-sharing";

jest.mock("expo-print", () => ({ printToFileAsync: jest.fn() }));
jest.mock("expo-sharing", () => ({ isAvailableAsync: jest.fn(), shareAsync: jest.fn() }));
const connection: LiveConnection = { baseUrl: "https://readbuddy.example/api/v1", learnerId: "00000000-0000-4000-8000-000000000001", role: "learner", session: { scopeKey: "synthetic-test", getAccessToken: async () => "synthetic-test-token" } };
const period = fixtures.learner.reporting_period;
function report(window: ReportingWindow = period): GeneratedReport {
  const statements = [{ evidence_ref: "e0001", text: "The reporting period contains 6 recorded sessions." }, { evidence_ref: "e0002", text: "Context 1, reading_accuracy: first 0.65, latest 0.90; unit proportion." }, { evidence_ref: "e0003", text: "Advisory only. No settings are changed." }];
  return { schema_version: "learner-ai-report-v1", status: "validated_narrative", provider: "local-ollama", learner_id: connection.learnerId, model: "qwen3:4b", generated_at: "2026-01-31T12:00:00Z", evidence: { ...fixtures.learner, reporting_period: window } as unknown as GeneratedReport["evidence"], approved_request: { schema_version: "report-narrative-v1", role: "learner", report_fingerprint: "a".repeat(64), approved_statements: statements }, narrative: { schema_version: "report-narrative-v1", report_fingerprint: "a".repeat(64), statements: [...statements] } };
}
function response(value: unknown, status = 200): Response { return { ok: status === 200, status, headers: { get: () => null }, text: async () => JSON.stringify(value) } as unknown as Response; }
function dynamicReport(url: string) { const u = new URL(url); return report({ start_at_utc: u.searchParams.get("start_at_utc")!, end_at_utc: u.searchParams.get("end_at_utc")! }); }
const oldLiveFlag = process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED;
const oldSyntheticFlag = process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED;
beforeEach(() => {
  jest.clearAllMocks();
  process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED = "1";
  jest.mocked(Print.printToFileAsync).mockResolvedValue({ uri: "file:///cache/generated.pdf", numberOfPages: 1 });
  jest.mocked(Sharing.isAvailableAsync).mockResolvedValue(true);
  jest.mocked(Sharing.shareAsync).mockResolvedValue(undefined);
});
afterEach(() => {
  jest.restoreAllMocks();
  if (oldLiveFlag === undefined) delete process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED;
  else process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED = oldLiveFlag;
  if (oldSyntheticFlag === undefined) delete process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED;
  else process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED = oldSyntheticFlag;
});

it.each([
  { development: true, flag: undefined, visible: false },
  { development: true, flag: "true", visible: false },
  { development: false, flag: undefined, visible: false },
  { development: false, flag: "1", visible: false },
  { development: true, flag: "1", visible: true },
])("shows Live AI only with the explicit development opt-in (%j)", ({ development, flag, visible }) => {
  jest.replaceProperty(globalThis as typeof globalThis & { __DEV__: boolean }, "__DEV__", development);
  if (flag === undefined) delete process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED;
  else process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED = flag;
  process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED = "1";
  const fetch = jest.spyOn(globalThis, "fetch").mockResolvedValue(response({}, 503));
  render(<LiveAiReport connection={connection} days={30} />);
  const action = screen.queryByRole("button", { name: "Generate AI Report" });
  expect(action !== null).toBe(visible);
  expect(fetch).not.toHaveBeenCalled();
});

it("keeps live progress and the separate demo report available with Live AI hidden", async () => {
  delete process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED;
  delete process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED;
  const fetch = jest.spyOn(globalThis, "fetch").mockImplementation(async url => {
    const query = new URL(String(url)).searchParams;
    return response({ ...fixtures.learner, reporting_period: { start_at_utc: query.get("start_at_utc"), end_at_utc: query.get("end_at_utc") } });
  });
  render(<DashboardModeBoundary liveConnection={connection} role="learner" periodDays={30}>
    <LearnerReadingReportView metrics={[]} periodStart={period.start_at_utc} periodEnd={period.end_at_utc} currentSummary={null} allowSaved />
  </DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  await screen.findByText("6 recorded sessions");
  expect(screen.queryByRole("button", { name: "Generate AI Report" })).toBeNull();
  fireEvent.press(screen.getByText("Use Demo Mode"));
  expect(screen.getByRole("header", { name: "My Reading Report" })).toBeTruthy();
  fireEvent.press(screen.getByRole("button", { name: "View Current Summary" }));
  expect(screen.getByTestId("current-summary-content")).toBeTruthy();
  fireEvent.press(screen.getByRole("button", { name: "View Saved AI Report" }));
  expect(screen.getByTestId("saved-ai-report-content")).toBeTruthy();
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/progress?"), expect.objectContaining({ method: "GET" }));
});
it("uses authenticated POST, refreshes once, and rejects other learner evidence or altered text", async () => {
  const transport = jest.fn().mockResolvedValueOnce(response({}, 401)).mockResolvedValueOnce(response(report()));
  const refresh = jest.fn(async () => "synthetic-refreshed-token");
  await createComponent4Client({ ...connection, session: { ...connection.session, refreshAccessToken: refresh } }, transport).generateAiReport(period);
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(transport).toHaveBeenCalledWith(expect.stringContaining("/ai-report?"), expect.objectContaining({ method: "POST", redirect: "error" }));
  const foreign = { ...report(), learner_id: "00000000-0000-4000-8000-000000000002" };
  expect(validGeneratedReport(foreign, connection, period)).toBe(false);
  expect(validGeneratedReport({ ...report(), private_profile: "Synthetic forbidden field" }, connection, period)).toBe(false);
  const altered = report(); altered.narrative.statements = [{ evidence_ref: "e0001", text: "Invented improvement" }];
  expect(validGeneratedReport(altered, connection, period)).toBe(false);
  expect(() => buildGeneratedAiReportHtml(altered, connection, period)).toThrow();
  await expect(createComponent4Client({ ...connection, role: "guardian" }, transport).generateAiReport(period)).rejects.toMatchObject({ failure: "forbidden" });
});
it("labels the session count in validated live report HTML", () => {
  const html = buildGeneratedAiReportHtml(report(), connection, period);
  expect(html).toContain("<p>6 recorded sessions.</p>");
  expect(html).not.toContain("recorded synthetic sessions");
});

it("preserves the missing-count message when the approved statements omit the count", () => {
  const result = report();
  result.approved_request.approved_statements = result.approved_request.approved_statements.slice(1);
  result.narrative.statements = result.narrative.statements.slice(1);
  expect(buildGeneratedAiReportHtml(result, connection, period)).toContain("<p>Session count unavailable.</p>");
});

it.each(["ios", "android", "web"] as const)("displays and exports exactly one validated report on %s without regenerating", async platform => {
  jest.replaceProperty(Platform, "OS", platform);
  const open = jest.spyOn(browser, "openBrowserReport").mockImplementation(() => {});
  const fetch = jest.spyOn(globalThis, "fetch").mockImplementation(async url => response(dynamicReport(String(url))));
  render(<LiveAiReport connection={connection} days={30} />);
  const label = platform === "web" ? "Print / Save Generated AI Report as PDF" : "Download Generated AI Report PDF";
  expect(screen.getByRole("button", { name: label })).toBeDisabled();
  fireEvent.press(screen.getByRole("button", { name: "Generate AI Report" }));
  await screen.findByTestId("generated-ai-report");
  for (const item of report().narrative.statements) expect(screen.getByText(item.text)).toBeTruthy();
  fireEvent.press(screen.getByRole("button", { name: label }));
  await screen.findByRole("alert");
  expect(fetch).toHaveBeenCalledTimes(1);
  if (platform === "web") {
    expect(open).toHaveBeenCalledTimes(1);
    expect(Print.printToFileAsync).not.toHaveBeenCalled();
  } else {
    expect(open).not.toHaveBeenCalled();
    expect(Print.printToFileAsync).toHaveBeenCalledTimes(1);
    expect(Sharing.shareAsync).toHaveBeenCalledWith("file:///cache/generated.pdf", expect.objectContaining({ mimeType: "application/pdf" }));
  }
  const html = platform === "web" ? open.mock.calls[0]![0] : jest.mocked(Print.printToFileAsync).mock.calls[0]![0]!.html!;
  expect(html).toContain("<p>6 recorded sessions.</p>");
  expect(html).not.toContain("recorded synthetic sessions");
  for (const item of report().narrative.statements) expect(html).toContain(escapeHtml(item.text));
  expect(html).not.toContain("DEMO-001"); expect(html).not.toContain("SYNTHETIC LOCAL AI PREVIEW");
  expect(html).toContain("90");
});
it.each([403, 503])("keeps report and PDF unavailable after HTTP %s without a demo fallback", async status => {
  jest.spyOn(globalThis, "fetch").mockResolvedValue(response({ error: { code: status === 403 ? "consent_required" : "ai_report_unavailable" } }, status));
  render(<LiveAiReport connection={connection} days={30} />);
  fireEvent.press(screen.getByRole("button", { name: "Generate AI Report" }));
  await screen.findByRole("alert");
  expect(screen.queryByTestId("generated-ai-report")).toBeNull();
  expect(screen.getByRole("button", { name: "Download Generated AI Report PDF" })).toBeDisabled();
  if (status === 403) expect(screen.getByText(/Learning-support consent must be confirmed/)).toBeTruthy();
});
it("cancels late replies and clears reports on account or reporting-period changes", async () => {
  let finish!: (value: Response) => void;
  const fetch = jest.spyOn(globalThis, "fetch").mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  const view = render(<LiveAiReport connection={connection} days={30} />);
  fireEvent.press(screen.getByRole("button", { name: "Generate AI Report" }));
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
  const generate = screen.getByRole("button", { name: "Generate AI Report" });
  expect(generate).toBeDisabled();
  fireEvent.press(generate);
  expect(fetch).toHaveBeenCalledTimes(1);
  fireEvent.press(screen.getByRole("button", { name: "Cancel AI Generation" }));
  await act(async () => { finish(response(dynamicReport(String(fetch.mock.calls[0]![0])))); });
  expect(screen.queryByTestId("generated-ai-report")).toBeNull();
  fetch.mockImplementation(async url => response(dynamicReport(String(url))));
  fireEvent.press(screen.getByRole("button", { name: "Generate AI Report" })); await screen.findByTestId("generated-ai-report");
  view.rerender(<LiveAiReport connection={{ ...connection, session: { ...connection.session, scopeKey: "different-account" } }} days={7} />);
  expect(screen.queryByTestId("generated-ai-report")).toBeNull();
  expect(screen.getByRole("button", { name: "Download Generated AI Report PDF" })).toBeDisabled();
});

it("removes an older report when regeneration fails validation", async () => {
  const fetch = jest.spyOn(globalThis, "fetch").mockImplementation(async url => response(dynamicReport(String(url))));
  render(<LiveAiReport connection={connection} days={30} />);
  fireEvent.press(screen.getByRole("button", { name: "Generate AI Report" })); await screen.findByTestId("generated-ai-report");
  fetch.mockImplementation(async url => { const result = dynamicReport(String(url)); result.narrative.statements = [{ evidence_ref: "e0001", text: "Unsupported claim" }]; return response(result); });
  fireEvent.press(screen.getByRole("button", { name: "Generate AI Report" }));
  await screen.findByText("The AI report could not be verified. No report is available to download.");
  expect(screen.queryByTestId("generated-ai-report")).toBeNull();
  expect(screen.getByRole("button", { name: "Download Generated AI Report PDF" })).toBeDisabled();
});
