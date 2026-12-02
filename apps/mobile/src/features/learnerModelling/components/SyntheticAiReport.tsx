import { useEffect, useRef, useState } from "react";
import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { generateSyntheticAiReport } from "../data/syntheticAiClient";
import { exportSyntheticAiReport } from "../export/localAiPdf";
import type { LocalReportSnapshot } from "../preview/localReportSnapshot";
import { usePp1Connection } from "../preview/Pp1Connection";
import { palette, radii } from "../theme";

/** Mounted only in the learner demonstration report, never the protected live view. */
export function SyntheticAiReport() {
  const connection = usePp1Connection();
  const baseUrl = connection?.baseUrl ?? process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_API_URL ?? "";
  if (!__DEV__ || process.env.EXPO_PUBLIC_COMPONENT4_SYNTHETIC_AI_ENABLED !== "1") return null;
  return <SyntheticReportContent key={baseUrl} baseUrl={baseUrl} />;
}
function SyntheticReportContent({ baseUrl }: { baseUrl: string }) {
  const [report, setReport] = useState<LocalReportSnapshot | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef<AbortController | null>(null);
  const current = useRef(true);
  useEffect(() => { current.current = true; return () => { current.current = false; pending.current?.abort(); }; }, []);
  const generate = async () => {
    const controller = new AbortController(); pending.current?.abort(); pending.current = controller;
    setLoading(true); setReport(null); setError("");
    try {
      const result = await generateSyntheticAiReport(baseUrl, controller.signal);
      if (current.current && !controller.signal.aborted) setReport(result);
    } catch { if (current.current && !controller.signal.aborted) setError("Synthetic AI report unavailable. Check the development server and local Ollama, then retry."); }
    finally { if (current.current && pending.current === controller) setLoading(false); }
  };
  const pdf = async () => {
    if (!report) return;
    setError("");
    const generation = pending.current;
    try { await exportSyntheticAiReport({ snapshot: report, platform: Platform.OS, isCurrent: () => current.current && pending.current === generation && !generation?.signal.aborted }); }
    catch { if (current.current) setError("Report export unavailable. Allow the report popup or try again."); }
  };
  return <View testID="synthetic-ai-report" style={styles.card}>
    <Text accessibilityRole="header" style={styles.heading}>Synthetic AI Demonstration</Text>
    <Text style={styles.text}>Fixed fictional six-session fixture. Separate from your selected journey and saved report. No learner records are used.</Text>
    <Text style={styles.text}>Advisory only. No settings are changed.</Text>
    {!baseUrl ? <Text accessibilityRole="alert" style={styles.text}>Configure the development HTTPS API address to generate a synthetic report.</Text> : null}
    <Pressable accessibilityRole="button" accessibilityState={{ disabled: loading || !baseUrl, busy: loading }} disabled={loading || !baseUrl} onPress={() => void generate()} style={styles.button}><Text style={styles.buttonText}>{loading ? "Generating Synthetic AI Report..." : "Generate Synthetic AI Report"}</Text></Pressable>
    {loading ? <Pressable accessibilityRole="button" onPress={() => { pending.current?.abort(); setLoading(false); }} style={styles.button}><Text style={styles.buttonText}>Cancel Generation</Text></Pressable> : null}
    {error ? <Text accessibilityRole="alert" style={styles.text}>{error}</Text> : null}
    {report ? <View testID="new-synthetic-ai-output" style={styles.card}>
      <Text accessibilityRole="header" style={styles.heading}>Newly Generated Synthetic AI Report</Text>
      <Text style={styles.text}>Synthetic Sample Data - local {report.model}. Generated: {report.generatedAt}</Text>
      <Text style={styles.text}>Fixed report period: {report.reportingStartUtc.slice(0, 10)} to {report.reportingEndUtc.slice(0, 10)} (end exclusive, UTC).</Text>
      {report.statements.map(text => <Text key={text} style={styles.text}>{text}</Text>)}
      <Pressable accessibilityRole="button" onPress={() => void pdf()} style={styles.button}><Text style={styles.buttonText}>{Platform.OS === "web" ? "Print / Save Synthetic AI Report as PDF" : "Download Synthetic AI Report PDF"}</Text></Pressable>
    </View> : null}
  </View>;
}
const styles = StyleSheet.create({ card: { backgroundColor: palette.surface, borderRadius: radii.medium, padding: 12, gap: 10 }, heading: { color: palette.primaryDark, fontSize: 18, fontWeight: "800" }, text: { color: palette.ink, fontSize: 15, lineHeight: 22 }, button: { minHeight: 48, padding: 12, alignItems: "center", justifyContent: "center", backgroundColor: palette.primarySoft, borderRadius: radii.small }, buttonText: { color: palette.primaryDark, fontSize: 15, fontWeight: "700" } });
