import { act, fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import { Text } from "react-native";
import finalizedSession from "../../../../../backend/tests/fixtures/component4/finalized_session_v1.json";
import fixtures from "./liveProjectionFixtures.json";
import { DashboardModeBoundary } from "../components/DashboardModeBoundary";
import type { LiveConnection, ReadingSessionInput } from "../data/component4Client";
import { GuardianSummaryScreen } from "../screens/GuardianSummaryScreen";
import { EducatorAnalyticsScreen } from "../screens/EducatorAnalyticsScreen";
import { LearnerProgressScreen } from "../screens/LearnerProgressScreen";

function config(role: LiveConnection["role"] = "learner"): LiveConnection {
  return { baseUrl: "https://readbuddy.example/api/v1", learnerId: "00000000-0000-4000-8000-000000000001", role,
    session: { scopeKey: "test-scope", getAccessToken: async () => "test-token" } };
}
function reply(value: unknown, status = 200): Response {
  return { ok: status >= 200 && status < 300, status, headers: { get: () => null }, text: async () => JSON.stringify(value) } as unknown as Response;
}
const originalFetch = global.fetch;
afterEach(() => { global.fetch = originalFetch; jest.restoreAllMocks(); });
function mockLive(role: LiveConnection["role"]) {
  const mock = jest.fn(async (url: string | URL | Request) => {
    const query = new URL(String(url)).searchParams;
    return reply({ ...fixtures[role], reporting_period: { start_at_utc: query.get("start_at_utc"), end_at_utc: query.get("end_at_utc") } });
  });
  global.fetch = mock as typeof fetch;
  return mock;
}
it.each(["learner", "guardian", "educator"] as const)("explicitly selects Live Mode on existing %s screen", async role => {
  const mock = mockLive(role);
  const Component = role === "learner" ? LearnerProgressScreen : role === "guardian" ? GuardianSummaryScreen : EducatorAnalyticsScreen;
  render(<Component periodDays={30} liveConnection={config(role)} />);
  expect(mock).not.toHaveBeenCalled();
  fireEvent.press(screen.getByText("Use Live Mode"));
  await screen.findByText("6 recorded sessions");
  expect(screen.queryByText("Sample Data")).toBeNull();
  expect(screen.queryByText("Download AI Report PDF")).toBeNull();
  expect(screen.queryByText("My Students")).toBeNull();
  expect(screen.getByText("Live Mode")).toBeTruthy();
  expect(mock).toHaveBeenCalledTimes(1);
});
it("does not mount demo children or fall back after consent denial; supports retry", async () => {
  const mock = jest.fn().mockResolvedValueOnce(reply({ error: { code: "consent_required" } }, 403));
  global.fetch = mock;
  const connection = config();
  render(<DashboardModeBoundary liveConnection={connection} role="learner" periodDays={30}><Text>DEMO-ONLY-CONTENT</Text></DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  await screen.findByText("Learning-support consent must be confirmed before this report is available.");
  expect(screen.queryByText("DEMO-ONLY-CONTENT")).toBeNull();
  mock.mockImplementation(async (url: string) => { const p = new URL(url).searchParams; return reply({ ...fixtures.learner, reporting_period: { start_at_utc: p.get("start_at_utc"), end_at_utc: p.get("end_at_utc") } }); });
  fireEvent.press(screen.getByText("Try Again"));
  await screen.findByText("6 recorded sessions");
  fireEvent.press(screen.getByText("Use Demo Mode"));
  expect(screen.getByText("DEMO-ONLY-CONTENT")).toBeTruthy();
});
it("shows empty evidence without sample results", async () => {
  global.fetch = jest.fn(async (url: string | URL | Request) => {
    const p = new URL(String(url)).searchParams;
    return reply({ ...fixtures.learner, included_session_count: 0, contexts: [], support_observations: [], difficulty_observations: [], reporting_period: { start_at_utc: p.get("start_at_utc"), end_at_utc: p.get("end_at_utc") } });
  }) as typeof fetch;
  render(<DashboardModeBoundary liveConnection={config()} role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  await screen.findByText("No reading results for this period yet.");
  expect(screen.queryByText("demo")).toBeNull();
});
it("blocks a mismatched role without issuing a request", () => {
  const mock = mockLive("learner");
  render(<DashboardModeBoundary liveConnection={config()} role="guardian" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  expect(screen.getByText("Sign in with an authorized account to view this report.")).toBeTruthy();
  expect(mock).not.toHaveBeenCalled();
});
it("aborts an in-flight request on leaving Live Mode and ignores late replies", async () => {
  let signal: AbortSignal | undefined;
  global.fetch = jest.fn((_url, options) => { signal = options?.signal as AbortSignal; return new Promise<Response>(() => {}); });
  render(<DashboardModeBoundary liveConnection={config()} role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  await waitFor(() => expect(signal).toBeDefined());
  fireEvent.press(screen.getByText("Use Demo Mode"));
  expect(signal?.aborted).toBe(true);
  expect(screen.getByText("demo")).toBeTruthy();
});
it("clears visible results when the account or learner changes", async () => {
  mockLive("learner");
  const first = config();
  const view = render(<DashboardModeBoundary liveConnection={first} role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  await screen.findByText("6 recorded sessions");
  global.fetch = jest.fn(async () => reply({ error: { code: "not_found" } }, 404));
  const next = { ...config(), learnerId: "00000000-0000-4000-8000-000000000099", session: { scopeKey: "next-account", getAccessToken: async () => "next-token" } };
  view.rerender(<DashboardModeBoundary liveConnection={next} role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  expect(screen.queryByText("6 recorded sessions")).toBeNull();
  await screen.findByText("This learner is not available to this account.");
  expect(screen.queryByText("demo")).toBeNull();
});

it("supports explicit cancellation and retry without mounting demo content", async () => {
  global.fetch = jest.fn(() => new Promise<Response>(() => {}));
  render(<DashboardModeBoundary liveConnection={config()} role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  fireEvent.press(screen.getByText("Cancel Loading"));
  expect(screen.getByText("The request was cancelled.")).toBeTruthy();
  expect(screen.queryByText("demo")).toBeNull();
  mockLive("learner");
  fireEvent.press(screen.getByText("Try Again"));
  await screen.findByText("6 recorded sessions");
});

it("submits the shared fixture only on action and reloads the reporting window after acknowledgment", async () => {
  const connection = { ...config(), learnerId: finalizedSession.learner_id };
  const mock = jest.fn(async (url: string | URL | Request, options?: RequestInit) => {
    if (options?.method === "POST") return reply({ id: "00000000-0000-4000-8000-000000000003", client_session_id: finalizedSession.client_session_id, created: true }, 201);
    const p = new URL(String(url)).searchParams;
    return reply({ ...fixtures.learner, reporting_period: { start_at_utc: p.get("start_at_utc"), end_at_utc: p.get("end_at_utc") } });
  });
  global.fetch = mock as typeof fetch;
  jest.useFakeTimers({ now: new Date("2026-01-10T12:00:00Z") });
  try {
    render(<DashboardModeBoundary liveConnection={connection} pendingSession={finalizedSession as ReadingSessionInput} role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
    expect(mock).not.toHaveBeenCalled();
    await act(async () => { fireEvent.press(screen.getByText("Use Live Mode")); });
    expect(screen.getByText("6 recorded sessions")).toBeTruthy();
    expect(mock).toHaveBeenCalledTimes(1);
    await act(async () => { fireEvent.press(screen.getByText("Submit Reading Session")); });
    expect(screen.getByText("Reading session received.")).toBeTruthy();
    expect(mock).toHaveBeenCalledTimes(3);
    expect(mock.mock.calls[1]?.[1]?.body).toBe(JSON.stringify(finalizedSession));
    expect(mock.mock.calls[2]?.[1]?.method).toBe("GET");
    expect(mock.mock.calls[2]?.[0]).toBe(mock.mock.calls[0]?.[0]);
    expect(screen.queryByText("Download AI Report PDF")).toBeNull();
  } finally {
    jest.useRealTimers();
  }
});

it("keeps live progress after a session POST is denied for missing consent", async () => {
  const connection = { ...config(), learnerId: finalizedSession.learner_id };
  const mock = mockLive("learner");

  jest.useFakeTimers({ now: new Date("2026-01-10T12:00:00Z") });
  try {
    render(
      <DashboardModeBoundary initialMode="live" liveConnection={connection}
        pendingSession={finalizedSession as ReadingSessionInput} role="learner" periodDays={30}>
        <Text>DEMO-ONLY-CONTENT</Text>
      </DashboardModeBoundary>,
    );
    await screen.findByText("6 recorded sessions");
    expect(mock).toHaveBeenCalledTimes(1);
    expect(mock).toHaveBeenNthCalledWith(1,
      expect.stringContaining(`/learners/${connection.learnerId}/progress?`),
      expect.objectContaining({ method: "GET" }),
    );

    mock.mockResolvedValueOnce(reply({
      error: {
        code: "consent_required",
        message: "Active consent verification interface is not yet available; session ingestion denied.",
      },
    }, 403));
    await act(async () => { fireEvent.press(screen.getByRole("button", { name: "Submit Reading Session" })); });

    expect(mock).toHaveBeenNthCalledWith(2,
      `${connection.baseUrl}/learner-modelling/reading-sessions`,
      expect.objectContaining({ method: "POST", body: JSON.stringify(finalizedSession) }),
    );
    expect(screen.getByText("Learning-support consent must be confirmed before this report is available.")).toBeTruthy();
    expect(screen.queryByText("Reading session received.")).toBeNull();
    expect(screen.queryByText("This reading session was already received.")).toBeNull();
    expect(mock).toHaveBeenCalledTimes(2);
    expect(screen.getByText("Live Mode")).toBeTruthy();
    expect(screen.queryByText("DEMO-ONLY-CONTENT")).toBeNull();
    expect(screen.getByText("6 recorded sessions")).toBeTruthy();
    expect(screen.getByText("90 %")).toBeTruthy();
  } finally {
    jest.useRealTimers();
  }
});

it("does not fall back on logout but permits explicitly returning to Demo Mode", async () => {
  mockLive("learner");
  const view = render(<DashboardModeBoundary liveConnection={config()} role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  fireEvent.press(screen.getByText("Use Live Mode"));
  await screen.findByText("6 recorded sessions");
  view.rerender(<DashboardModeBoundary role="learner" periodDays={30}><Text>demo</Text></DashboardModeBoundary>);
  expect(screen.queryByText("6 recorded sessions")).toBeNull();
  expect(screen.queryByText("demo")).toBeNull();
  expect(screen.getByText("Sign in with an authorized account to view this report.")).toBeTruthy();
  fireEvent.press(screen.getByText("Use Demo Mode"));
  expect(screen.getByText("demo")).toBeTruthy();
});
