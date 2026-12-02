import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Platform, Pressable, Text, View } from "react-native";
import { Component4ApiError, createComponent4Client, type LiveConnection, type ReportingWindow } from "../data/component4Client";
import type { GeneratedReport } from "../data/generatedReport";
import { exportGeneratedAiReport } from "../export/localAiPdf";
import { reportStyles as s } from "./LearnerReportLayout";

type ReportState = { owner: string; days: number; window: ReportingWindow } & ({ status: "loading" } | { status: "error"; message: string } | { status: "ready"; report: GeneratedReport });
export function LiveAiReport({ connection, days }: { connection: LiveConnection; days: number }) {
  if (!__DEV__ || process.env.EXPO_PUBLIC_COMPONENT4_LIVE_AI_ENABLED !== "1" || connection.role !== "learner") return null;
  return <LiveAiReportContent key={`${connection.session.scopeKey}:${connection.role}:${connection.learnerId}:${connection.baseUrl}:${days}`} connection={connection} days={days} />;
}
function LiveAiReportContent({ connection, days }: { connection: LiveConnection; days: number }) {
  const owner = `${connection.session.scopeKey}:${connection.role}:${connection.learnerId}:${connection.baseUrl}`;
  const [state, setState] = useState<ReportState>();
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState("");
  const generation = useRef(0); const controller = useRef<AbortController | undefined>(undefined);
  useEffect(() => () => { generation.current++; controller.current?.abort(); }, []);
  const current = state?.owner === owner && state.days === days ? state : undefined;
  const busy = current?.status === "loading";
  if (connection.role !== "learner") return null;
  async function generate() {
    if (busy) return;
    const id = ++generation.current; controller.current?.abort(); const request = new AbortController(); controller.current = request;
    const end = new Date(); const window = { start_at_utc: new Date(end.getTime() - days * 86400000).toISOString(), end_at_utc: end.toISOString() };
    setNotice(""); setState({ owner, days, window, status: "loading" });
    try {
      const report = await createComponent4Client(connection).generateAiReport(window, request.signal);
      if (!request.signal.aborted && generation.current === id) setState({ owner, days, window, status: "ready", report });
    } catch (error) {
      if (generation.current !== id || request.signal.aborted) return;
      const code = error instanceof Component4ApiError ? error.failure : "temporarily_unavailable";
      const message = code === "consent_required" ? "Learning-support consent must be confirmed before an AI report can be generated." : code === "authentication_required" ? "Please sign in again to generate a report." : code === "forbidden" || code === "learner_unavailable" ? "This account cannot generate a report for this learner." : code === "invalid_response" ? "The AI report could not be verified. No report is available to download." : "AI report generation is unavailable. Check the local model configuration and try again.";
      setState({ owner, days, window, status: "error", message });
    }
  }
  async function download() {
    if (current?.status !== "ready" || exporting) return;
    const id = generation.current; setExporting(true); setNotice("");
    try {
      await exportGeneratedAiReport({ report: current.report, connection, window: current.window, platform: Platform.OS, isCurrent: () => generation.current === id });
      if (generation.current === id) setNotice(Platform.OS === "web" ? "Report opened. Choose Save as PDF in the print dialog. Saving is not confirmed." : "Share sheet closed. Choose Save to Files to keep a copy; saving is not confirmed.");
    } catch { if (generation.current === id) setNotice("PDF export could not open. Allow report popups on web or try again. No saved copy is confirmed."); }
    finally { if (generation.current === id) setExporting(false); }
  }
  return <View style={s.card}>
    <Text accessibilityRole="header" style={s.heading}>My Reading Report</Text>
    <Text style={s.body}>Generate a local AI report from authorized reading evidence. Advisory only; settings stay unchanged.</Text>
    <Pressable accessibilityRole="button" disabled={busy || exporting} accessibilityState={{ disabled: busy || exporting }} onPress={() => void generate()} style={s.primaryAction}><Text style={s.primaryLabel}>Generate AI Report</Text></Pressable>
    {busy ? <><ActivityIndicator accessibilityLabel="Generating AI report" /><Pressable accessibilityRole="button" onPress={() => { controller.current?.abort(); generation.current++; setState(undefined); setNotice("Generation cancelled. No new report is available."); }} style={s.previewLink}><Text style={s.body}>Cancel AI Generation</Text></Pressable></> : null}
    {current?.status === "error" ? <Text accessibilityRole="alert" style={s.body}>{current.message}</Text> : null}
    {current?.status === "ready" ? <View testID="generated-ai-report"><Text style={s.heading}>Validated local AI report</Text><Text style={s.period}>{current.report.model}{" \u00b7 "}{current.report.generated_at}</Text>{current.report.narrative.statements.map(item => <Text key={item.evidence_ref} style={s.body}>{item.text}</Text>)}</View> : null}
    <Pressable accessibilityRole="button" disabled={current?.status !== "ready" || exporting} accessibilityState={{ disabled: current?.status !== "ready" || exporting, busy: exporting }} onPress={() => void download()} style={s.primaryAction}><Text style={s.primaryLabel}>{Platform.OS === "web" ? "Print / Save Generated AI Report as PDF" : "Download Generated AI Report PDF"}</Text></Pressable>
    {notice ? <Text accessibilityRole="alert" style={s.body}>{notice}</Text> : null}
    <Text style={s.body}>The previously saved fictional AI report is available separately in Demo Mode. It is never substituted for a live report.</Text>
  </View>;
}
