import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { Platform } from "react-native";
import * as Print from "expo-print";
import * as Sharing from "expo-sharing";
import * as client from "../data/syntheticAiClient";
import { SyntheticAiReport } from "../components/SyntheticAiReport";
import { LearnerReadingReportView } from "../components/LearnerReadingReportView";
import * as browser from "../export/browserAiPdf";
import { exportSyntheticAiReport, escapeHtml } from "../export/localAiPdf";
import contract from "../preview/syntheticReportDisplayContract.json";

jest.mock("expo-print", () => ({ printToFileAsync: jest.fn() }));
jest.mock("expo-sharing", () => ({ isAvailableAsync: jest.fn(), shareAsync: jest.fn() }));
const base = "https://readbuddy.example/api/v1";
const oldFlag = process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED;
const oldBase = process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_API_URL;
function snapshot() { return { schemaVersion: "synthetic-local-report-v1", synthetic: true, validated: true, source: "local-ollama", model: "qwen3:4b", generatedAt: "2026-01-02T00:00:00+00:00", ...contract, statements: [...contract.statements] }; }
function response(data: unknown, status = 200) { return { status, headers: { get: () => null }, text: async () => JSON.stringify(data) } as unknown as Response; }
beforeEach(() => {
  process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED = "1";
  process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_API_URL = base;
  jest.mocked(Print.printToFileAsync).mockResolvedValue({ uri: "file:///cache/synthetic.pdf", numberOfPages: 1 });
  jest.mocked(Sharing.isAvailableAsync).mockResolvedValue(true);
  jest.mocked(Sharing.shareAsync).mockResolvedValue(undefined);
});
afterEach(() => {
  jest.restoreAllMocks(); jest.clearAllMocks();
  if (oldFlag === undefined) delete process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED; else process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED = oldFlag;
  if (oldBase === undefined) delete process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_API_URL; else process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_API_URL = oldBase;
});
it("posts no credentials, learner IDs, selected evidence or body; validates the fixed catalogue", async () => {
  const transport = jest.fn().mockResolvedValue(response(snapshot()));
  const report = await client.generateSyntheticAiReport(base, new AbortController().signal, transport);
  expect(report.statements).toEqual(contract.statements);
  expect(transport).toHaveBeenCalledWith(`${base}/learner-modelling/demo/synthetic-ai-report`, expect.objectContaining({ method: "POST", credentials: "omit", redirect: "error" }));
  const options = transport.mock.calls[0][1];
  expect(options.body).toBeUndefined(); expect(options.headers).toBeUndefined();
});
it.each(["http://readbuddy.example/api/v1", "https://user:secret@readbuddy.example/api/v1", "https://readbuddy.example/api/v1?learner_id=fictional"])("rejects invalid server %s before networking", async (url) => {
  const transport = jest.fn();
  await expect(client.generateSyntheticAiReport(url, new AbortController().signal, transport)).rejects.toThrow();
  expect(transport).not.toHaveBeenCalled();
});
it.each(["altered", "failure", "malformed", "oversized"])("rejects %s without a saved fallback", async (kind) => {
  const data = snapshot(); if (kind === "altered") data.statements[0] = "Invented progress";
  const result = response(data, kind === "failure" ? 503 : 200);
  if (kind === "malformed") result.text = async () => "not json";
  if (kind === "oversized") result.text = async () => "x".repeat(100001);
  await expect(client.generateSyntheticAiReport(base, new AbortController().signal, jest.fn().mockResolvedValue(result))).rejects.toThrow("Synthetic AI report unavailable");
});
it("requires an explicit UI opt-in and never generates on mount", () => {
  const call = jest.spyOn(client, "generateSyntheticAiReport");
  delete process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED;
  const view = render(<SyntheticAiReport />);
  expect(screen.queryByText("Generate Synthetic AI Report")).toBeNull();
  process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED = "1"; view.rerender(<SyntheticAiReport />);
  expect(screen.getByText("Generate Synthetic AI Report")).toBeTruthy(); expect(call).not.toHaveBeenCalled();
});
it("shows missing configuration and does not send a request", () => {
  delete process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_API_URL;
  const call = jest.spyOn(client, "generateSyntheticAiReport"); render(<SyntheticAiReport />);
  expect(screen.getByText(/Configure the development HTTPS/)).toBeTruthy();
  fireEvent.press(screen.getByText("Generate Synthetic AI Report")); expect(call).not.toHaveBeenCalled();
});
it("shows new synthetic output separately and exports that exact response without another AI call", async () => {
  const data = snapshot();
  const call = jest.spyOn(client, "generateSyntheticAiReport").mockResolvedValue(data as Awaited<ReturnType<typeof client.generateSyntheticAiReport>>);
  render(<LearnerReadingReportView metrics={[]} periodStart={contract.reportingStartUtc} periodEnd={contract.reportingEndUtc} currentSummary={null} allowSaved />);
  expect(screen.getByText("Previously Saved AI Report")).toBeTruthy(); expect(screen.queryByTestId("saved-ai-report-content")).toBeNull();
  fireEvent.press(screen.getByText("Generate Synthetic AI Report"));
  await waitFor(() => expect(screen.getByText("Newly Generated Synthetic AI Report")).toBeTruthy());
  fireEvent.press(screen.getByText("Download Synthetic AI Report PDF"));
  await waitFor(() => expect(Print.printToFileAsync).toHaveBeenCalled());
  const html = jest.mocked(Print.printToFileAsync).mock.calls[0]![0]!.html;
  expect(html).toContain("<p>6 recorded synthetic sessions.</p>");
  for (const text of data.statements) expect(html).toContain(escapeHtml(text));
  expect(html).toContain("NEWLY GENERATED SYNTHETIC REPORT"); expect(html).not.toContain("OFFLINE SNAPSHOT");
  expect(call).toHaveBeenCalledTimes(1); expect(screen.queryByTestId("saved-ai-report-content")).toBeNull();
});
it("shows safe failure, permits retry and never silently displays a bundled report", async () => {
  const call = jest.spyOn(client, "generateSyntheticAiReport").mockRejectedValueOnce(new Error("private detail")).mockResolvedValue(snapshot() as Awaited<ReturnType<typeof client.generateSyntheticAiReport>>);
  render(<SyntheticAiReport />); fireEvent.press(screen.getByText("Generate Synthetic AI Report"));
  await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
  expect(screen.queryByText("private detail")).toBeNull(); expect(screen.queryByTestId("new-synthetic-ai-output")).toBeNull();
  fireEvent.press(screen.getByText("Generate Synthetic AI Report"));
  await waitFor(() => expect(screen.getByTestId("new-synthetic-ai-output")).toBeTruthy()); expect(call).toHaveBeenCalledTimes(2);
});
it("cancels and ignores late responses, and aborts on navigation", async () => {
  let complete!: (value: Awaited<ReturnType<typeof client.generateSyntheticAiReport>>) => void;
  const call = jest.spyOn(client, "generateSyntheticAiReport").mockImplementation(() => new Promise(resolve => { complete = resolve; }));
  const view = render(<SyntheticAiReport />); fireEvent.press(screen.getByText("Generate Synthetic AI Report"));
  expect(screen.getByText("Generating Synthetic AI Report...")).toBeTruthy();
  fireEvent.press(screen.getByText("Cancel Generation"));
  expect(call.mock.calls[0]![1]!.aborted).toBe(true);
  await act(async () => complete(snapshot() as Awaited<ReturnType<typeof client.generateSyntheticAiReport>>));
  expect(screen.queryByTestId("new-synthetic-ai-output")).toBeNull();
  fireEvent.press(screen.getByText("Generate Synthetic AI Report")); view.unmount(); expect(call.mock.calls[1]![1]!.aborted).toBe(true);
});
it("does not mount the synthetic action in a report with demo access disabled", () => {
  render(<LearnerReadingReportView metrics={[]} periodStart={contract.reportingStartUtc} periodEnd={contract.reportingEndUtc} currentSummary={null} />);
  expect(screen.queryByText("Generate Synthetic AI Report")).toBeNull();
});
it("exports the generated synthetic response through the browser helper and propagates popup failure", async () => {
  const open = jest.spyOn(browser, "openBrowserReport").mockImplementation(() => { throw new Error("Popup blocked"); });
  await expect(exportSyntheticAiReport({ snapshot: snapshot(), platform: "web" })).rejects.toThrow("Popup blocked");
  expect(open).toHaveBeenCalledTimes(1); expect(Print.printToFileAsync).not.toHaveBeenCalled();
  expect(open.mock.calls[0]![0]).toContain("<p>6 recorded synthetic sessions.</p>");
});
it("shows a friendly export error without regenerating", async () => {
  jest.replaceProperty(Platform, "OS", "web");
  jest.spyOn(browser, "openBrowserReport").mockImplementation(() => { throw new Error("Popup blocked"); });
  const call = jest.spyOn(client, "generateSyntheticAiReport").mockResolvedValue(snapshot() as Awaited<ReturnType<typeof client.generateSyntheticAiReport>>);
  render(<SyntheticAiReport />); fireEvent.press(screen.getByText("Generate Synthetic AI Report"));
  await waitFor(() => expect(screen.getByTestId("new-synthetic-ai-output")).toBeTruthy());
  fireEvent.press(screen.getByText("Print / Save Synthetic AI Report as PDF"));
  await waitFor(() => expect(screen.getByText(/Report export unavailable/)).toBeTruthy()); expect(call).toHaveBeenCalledTimes(1);
});
