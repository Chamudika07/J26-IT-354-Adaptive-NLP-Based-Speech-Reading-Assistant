import { act, fireEvent, render, screen, within } from "@testing-library/react-native";
import { Dimensions, StyleSheet } from "react-native";
import { LearnerSuggestionsScreen } from "../screens/LearnerSuggestionsScreen";
import { ConnectedLearnerJourney } from "../components/ConnectedLearnerJourney";
import { DeveloperTestBoundary } from "../preview/DeveloperTestSession";
import { Pp1ConnectionContext } from "../preview/Pp1Connection";
import savedRecommendation from "../preview/backendRecommendationSnapshot.json";
import { selectConnectedReplay } from "../preview/connectedSessionPreview";
import { buildSyntheticDashboard } from "../preview/syntheticData";
import { publishScenario } from "../preview/selectedScenario";

beforeEach(() => { publishScenario(null); delete process.env.EXPO_PUBLIC_COMPONENT4_DEVELOPER_TOOLS; });
it("shows overview evidence and supplied reasons without inventing exact rules", () => {
  const dashboard = buildSyntheticDashboard("learner", 30);
  render(<LearnerSuggestionsScreen dashboard={dashboard} demoMode periodDays={30} />);
  expect(screen.getByRole("header", { name: "My Reading Tips" })).toBeTruthy();
  expect(screen.getAllByText("Demo \u00b7 Fictional data")).toHaveLength(1);
  expect(screen.queryByText("Sample Data")).toBeNull();
  expect(screen.getByText(dashboard.recommendation.explanation)).toBeTruthy();
  expect(screen.getByText(dashboard.recommendation.supportSuggestion)).toBeTruthy();
  expect(screen.getByRole("header", { name: "Suggested changes" })).toBeTruthy();
  expect(screen.getByRole("header", { name: "Latest sample measurements" })).toBeTruthy();
  expect(screen.queryByRole("header", { name: "Latest reading session" })).toBeNull();
  const accuracy = dashboard.metrics.find(metric => metric.key === "reading_accuracy")!;
  expect(within(screen.getByTestId("tip-Reading Accuracy (%)")).getByText(`${accuracy.latestValue}%`)).toBeTruthy();
  const toggle = screen.getByRole("button", { name: "Why This Tip?" });
  expect(StyleSheet.flatten(toggle.props.style).minHeight).toBeGreaterThanOrEqual(44);
  fireEvent.press(toggle);
  expect(screen.getByRole("header", { name: "Sample reading history" })).toBeTruthy();
  expect(screen.getByText(`Completed sample sessions: ${dashboard.includedSessionCount}`)).toBeTruthy();
  expect(screen.getByText("Comparable-session averages are unavailable in this preview.")).toBeTruthy();
  for (const code of dashboard.recommendation.reasonCodes) expect(screen.getByText(`Reason code: ${code}`)).toBeTruthy();
  expect(screen.getByText("Exact rule conditions: Unavailable.")).toBeTruthy();
  expect(screen.getByText("Decision evidence: Unavailable")).toBeTruthy();
  expect(screen.getByText(`Reading context: ${dashboard.contextSummary}`)).toBeTruthy();
  expect(screen.getByRole("header", { name: "Current reading support" })).toBeTruthy();
  expect(screen.getByText("Support settings are unavailable in this preview.")).toBeTruthy();
  expect(screen.queryByText("Settings recorded for this sample tip.")).toBeNull();
  for (const metric of dashboard.metrics) {
    const label = metric.key === "reading_accuracy" ? "Reading Accuracy (%)" : metric.key === "reading_fluency_wpm" ? "Reading Speed (WPM)" : "Hesitations per 100 attempted words";
    expect(within(screen.getByTestId(`tip-evidence-${label}`)).getByText(`Progress evidence: ${metric.evidenceLabel}`)).toBeTruthy();
  }
});
it("keeps a hold recommendation as advice without presenting it as a suggested change", () => {
  const dashboard = buildSyntheticDashboard("learner", 7);
  render(<LearnerSuggestionsScreen dashboard={dashboard} demoMode periodDays={7} />);
  expect(screen.getByRole("header", { name: "Keep current support" })).toBeTruthy();
  expect(screen.getByText(dashboard.recommendation.supportSuggestion)).toBeTruthy();
  expect(screen.queryByRole("header", { name: "Suggested changes" })).toBeNull();
});

it.each(["offline", "connected"])("uses the active %s scenario and its backend explanations faithfully", mode => {
  const artifact = selectConnectedReplay({ index: 3, development: true, demoMode: true, role: "learner" })!;
  const navigate = jest.fn();
  const network = jest.spyOn(globalThis, "fetch");
  try {
    render(<Pp1ConnectionContext.Provider value={mode === "connected" ? { baseUrl: "https://example.test/api/v1", session: { scopeKey: "tips-test", getAccessToken: async () => "test" } } : undefined}>
      <DeveloperTestBoundary enabled><ConnectedLearnerJourney artifact={artifact} destination="suggestions" onNavigate={navigate} /></DeveloperTestBoundary>
    </Pp1ConnectionContext.Provider>);
    expect(screen.getByRole("header", { name: artifact.recommendation!.action })).toBeTruthy();
    expect(screen.getAllByText(mode === "connected" ? "Synthetic Sample Data \u00b7 Calculated on laptop" : "Demo \u00b7 Fictional data")).toHaveLength(1);
    for (const reason of new Set([...artifact.recommendationExplanation, ...artifact.recommendation!.reasons])) expect(screen.getAllByText(reason)).toHaveLength(1);
    const accuracy = artifact.metrics.find(metric => metric.metric_name === "reading_accuracy")!;
    expect(screen.getByRole("header", { name: "Latest reading session" })).toBeTruthy();
    expect(screen.queryByText(/Completed sample sessions:/)).toBeNull();
    const latest = artifact.history.at(-1)!;
    expect(within(screen.getByTestId("tip-Reading Accuracy (%)")).getByText(`${Number(latest.accuracy) * 100}%`)).toBeTruthy();
    expect(within(screen.getByTestId("tip-Reading Speed (WPM)")).getByText(`${Number(latest.wpm)} WPM`)).toBeTruthy();
    expect(within(screen.getByTestId("tip-Hesitations per 100 attempted words")).getByText(String(Number(latest.hesitation) * 100))).toBeTruthy();
    expect(screen.getByText("ADVISORY ONLY")).toBeTruthy();
    expect(screen.getByText("No settings or reading level were changed automatically.")).toBeTruthy();
    if (artifact.recommendation!.proposed.length) {
      expect(screen.getByRole("header", { name: "Suggested changes" })).toBeTruthy();
      for (const proposal of artifact.recommendation!.proposed) expect(screen.getByText(proposal)).toBeTruthy();
    }
    fireEvent.press(screen.getByRole("button", { name: "Why This Tip?" }));
    expect(screen.getByRole("header", { name: "Comparable reading sessions" })).toBeTruthy();
    expect(screen.getByText("Reading tips use completed sessions with the same activity, difficulty, and support mode.")).toBeTruthy();
    expect(screen.getByText(`Completed sample sessions: ${artifact.includedSessionCount}`)).toBeTruthy();
    expect(screen.getByText("Comparable-session averages are unavailable in this preview.")).toBeTruthy();
    expect(screen.getByText(`Decision evidence: ${artifact.recommendation!.evidence_state}`)).toBeTruthy();
    expect(screen.getByRole("header", { name: "Current reading support" })).toBeTruthy();
    expect(screen.getByText(artifact.recommendation!.current)).toBeTruthy();
    expect(screen.getByText("Settings recorded for this sample tip.")).toBeTruthy();
    expect(within(screen.getByTestId("tip-evidence-Reading Accuracy (%)")).getByText(`Progress evidence: ${accuracy.evidence_state}`)).toBeTruthy();
    expect(screen.getByText("Evidence status is not a confidence score.")).toBeTruthy();
    expect(screen.getByText("Exact rule conditions: Unavailable.")).toBeTruthy();
    for (const limitation of new Set([...artifact.recommendation!.limitations, artifact.recommendation!.disclaimer, artifact.disclaimer])) expect(screen.getByText(limitation)).toBeTruthy();
    fireEvent.press(screen.getByRole("button", { name: "Next: My Reading Report" }));
    expect(navigate).toHaveBeenCalledWith("report");
    expect(network).not.toHaveBeenCalled();
  } finally { network.mockRestore(); }
});
it("does not fabricate measurements, evidence quality or a decision for an empty scenario", () => {
  const artifact = selectConnectedReplay({ index: 0, development: true, demoMode: true, role: "learner" })!;
  render(<DeveloperTestBoundary enabled><ConnectedLearnerJourney artifact={artifact} destination="suggestions" /></DeveloperTestBoundary>);
  expect(screen.getByText("Keep reading to find a helpful tip.")).toBeTruthy();
  expect(screen.getAllByText("Unavailable")).toHaveLength(3);
  for (const reason of artifact.recommendationExplanation) expect(screen.getByText(reason)).toBeTruthy();
  fireEvent.press(screen.getByRole("button", { name: "Why This Tip?" }));
  expect(screen.getByText("Completed sample sessions: 0")).toBeTruthy();
  expect(screen.getByText("Decision evidence: Unavailable")).toBeTruthy();
  expect(screen.queryByText("Evidence status is not a confidence score.")).toBeNull();
  expect(screen.getByText("Support settings are unavailable in this preview.")).toBeTruthy();
  expect(screen.queryByText("Settings recorded for this sample tip.")).toBeNull();
  expect(screen.queryByRole("header", { name: "Suggested changes" })).toBeNull();
});

it("keeps a missing latest-session measurement unavailable even when an older result exists", () => {
  const artifact = selectConnectedReplay({ index: 2, development: true, demoMode: true, role: "learner" })!;
  const [first, latest] = artifact.history;
  const earlierWpm = first!.wpm;
  const history = [first!, { ...latest!, wpm: null, hesitation: "0" }];
  const metrics = artifact.metrics.map(metric => metric.metric_name === "reading_fluency_wpm"
    ? { ...metric, latest_value: earlierWpm }
    : metric);
  render(<DeveloperTestBoundary enabled><ConnectedLearnerJourney artifact={{ ...artifact, history, metrics }} destination="suggestions" /></DeveloperTestBoundary>);

  const speed = within(screen.getByTestId("tip-Reading Speed (WPM)"));
  expect(speed.getByText("Unavailable")).toBeTruthy();
  expect(speed.queryByText(`${earlierWpm} WPM`)).toBeNull();
  expect(within(screen.getByTestId("tip-Hesitations per 100 attempted words")).getByText("0")).toBeTruthy();
  expect(screen.getByText("There are not enough comparable reading results to recommend a change yet.")).toBeTruthy();
  fireEvent.press(screen.getByRole("button", { name: "Why This Tip?" }));
  expect(screen.getByText("Completed sample sessions: 2")).toBeTruthy();
  expect(screen.getByText("Comparable-session averages are unavailable in this preview.")).toBeTruthy();
});

it("shows saved advice without inventing a session count or latest measurements", () => {
  process.env.EXPO_PUBLIC_COMPONENT4_DEVELOPER_TOOLS = "1";
  const dashboard = buildSyntheticDashboard("learner", 30);
  try {
    render(<LearnerSuggestionsScreen dashboard={dashboard} demoMode periodDays={30} />);
    fireEvent.press(screen.getByRole("button", { name: "View backend synthetic recommendation" }));
    expect(screen.getByRole("header", { name: "Comparable reading sessions" })).toBeTruthy();
    expect(screen.getByText("Session count and comparable-session averages are unavailable in this preview.")).toBeTruthy();
    expect(screen.queryByText(/Completed sample sessions:/)).toBeNull();
    expect(screen.queryByTestId("tip-Reading Accuracy (%)")).toBeNull();
    expect(screen.getByRole("header", { name: "Current reading support" })).toBeTruthy();
    expect(screen.getByText(savedRecommendation.presentation.current)).toBeTruthy();
    expect(screen.getByText("Settings recorded for this sample tip.")).toBeTruthy();
    expect(screen.getByRole("header", { name: "Suggested changes" })).toBeTruthy();
    expect(screen.getByText(savedRecommendation.presentation.proposed.join(" "))).toBeTruthy();
    expect(screen.getByText("No settings were changed. Review ideas with a parent or teacher.")).toBeTruthy();
    fireEvent.press(screen.getByRole("button", { name: "Return to demo suggestions" }));
    expect(screen.getByRole("header", { name: "Latest sample measurements" })).toBeTruthy();
  } finally { delete process.env.EXPO_PUBLIC_COMPONENT4_DEVELOPER_TOOLS; }
});

it("adds decorative book artwork and meaningful icons without changing the recommendation or announcements", () => {
  const dashboard = buildSyntheticDashboard("learner", 30);
  render(<LearnerSuggestionsScreen dashboard={dashboard} demoMode periodDays={30} />);
  const book = screen.getByTestId("tips-reading-illustration", { includeHiddenElements: true });
  expect(book.props.accessibilityElementsHidden).toBe(true);
  expect(book.props.importantForAccessibility).toBe("no-hide-descendants");
  expect(screen.queryByLabelText("ReadBuddy smiling book character")).toBeNull();
  expect(screen.getByLabelText("ReadBuddy smiling book character", { includeHiddenElements: true })).toBeTruthy();
  const icons = screen.getAllByTestId("tips-pictorial-icon", { includeHiddenElements: true });
  expect(icons).toHaveLength(3);
  for (const icon of icons) {
    expect(icon.props.accessibilityElementsHidden).toBe(true);
    expect(icon.props.importantForAccessibility).toBe("no-hide-descendants");
    expect(icon.props.pointerEvents).toBe("none");
    expect(StyleSheet.flatten(icon.props.style).position).toBeUndefined();
  }
  expect(screen.getByText(dashboard.recommendation.explanation)).toBeTruthy();
  expect(screen.getByText(dashboard.recommendation.supportSuggestion)).toBeTruthy();
  expect(screen.getByText("ADVISORY ONLY")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Why This Tip?" }).props.accessibilityState.expanded).toBe(false);
});

it("keeps Tips headings, evidence and actions readable with large text on a small iPhone", () => {
  const original = { window: Dimensions.get("window"), screen: Dimensions.get("screen") };
  act(() => Dimensions.set({ window: { width: 320, height: 568, scale: 2, fontScale: 2 } }));
  const dashboard = buildSyntheticDashboard("learner", 30);
  const view = render(<LearnerSuggestionsScreen dashboard={dashboard} demoMode periodDays={30} />);
  try {
    for (const name of ["My Reading Tips", "Why this recommendation?", "What should I do next?"]) {
      const heading = screen.getByRole("header", { name });
      expect(heading.props.allowFontScaling).not.toBe(false);
      expect(StyleSheet.flatten(heading.props.style).height).toBeUndefined();
    }
    fireEvent.press(screen.getByRole("button", { name: "Why This Tip?" }));
    expect(screen.getByText("Exact rule conditions: Unavailable.")).toBeTruthy();
    expect(screen.getByText("No settings or reading level were changed automatically.")).toBeTruthy();
  } finally { view.unmount(); act(() => Dimensions.set(original)); }
});
