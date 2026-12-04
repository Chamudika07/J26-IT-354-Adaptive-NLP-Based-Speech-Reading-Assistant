import { useRef, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { PreviewChoiceGroup } from "../components/PreviewChoiceGroup";
import { palette, radii, spacing } from "../theme";

const DIFFICULTY = [
  { value: "easy", label: "Easy" },
  { value: "in_between", label: "In between" },
  { value: "hard", label: "Hard" },
] as const;
const COMFORT = [
  { value: "comfortable", label: "Comfortable" },
  { value: "in_between", label: "In between" },
  { value: "uncomfortable", label: "Uncomfortable" },
] as const;
const CONTINUE = [
  { value: "yes", label: "Yes" },
  { value: "maybe_later", label: "Maybe later" },
  { value: "no", label: "No" },
] as const;

type FeedbackAnswers = Readonly<{
  difficulty?: (typeof DIFFICULTY)[number]["value"];
  comfort?: (typeof COMFORT)[number]["value"];
  willingnessToContinue?: (typeof CONTINUE)[number]["value"];
}>;

type Props = {
  sessionId: string;
  onSubmit: (sessionId: string, answers: FeedbackAnswers) => Promise<void> | void;
  onSkip: () => void;
};

/** Standalone prompt for a confirmed session. The caller owns submission and navigation. */
export function PostSessionFeedbackPrompt(props: Props) {
  return <FeedbackForm key={props.sessionId} {...props} />;
}

function FeedbackForm({ sessionId, onSubmit, onSkip }: Props) {
  const [answers, setAnswers] = useState<FeedbackAnswers>({});
  const [status, setStatus] = useState<"ready" | "pending" | "error" | "sent" | "skipped">("ready");
  // Claim the action immediately, including repeated presses before React rerenders.
  const locked = useRef(false);

  const pending = status === "pending";
  const closed = status === "sent" || status === "skipped";
  const empty = Object.keys(answers).length === 0;
  const sendDisabled = empty || pending;

  async function sendFeedback() {
    if (empty || locked.current) return;
    locked.current = true;
    setStatus("pending");
    try {
      await onSubmit(sessionId, answers);
      setStatus("sent");
    } catch {
      locked.current = false;
      setStatus("error");
    }
  }

  function skipFeedback() {
    if (locked.current) return;
    locked.current = true;
    setStatus("skipped");
    onSkip();
  }

  return (
    <View style={styles.form}>
      <Text accessibilityRole="header" style={styles.title}>How was your reading?</Text>
      {closed ? (
        <Text accessibilityRole="alert" style={styles.text}>
          {status === "sent" ? "Thanks for your feedback." : "Feedback skipped."}
        </Text>
      ) : (
        <>
          <Text style={styles.text}>You can answer any question or skip.</Text>
          <PreviewChoiceGroup label="How hard was this reading?" choices={DIFFICULTY}
            selected={answers.difficulty} disabled={pending}
            onSelect={difficulty => setAnswers(current => ({ ...current, difficulty }))} />
          <PreviewChoiceGroup label="How comfortable did reading feel?" choices={COMFORT}
            selected={answers.comfort} disabled={pending}
            onSelect={comfort => setAnswers(current => ({ ...current, comfort }))} />
          <PreviewChoiceGroup label="Would you like to read a little more now?" choices={CONTINUE}
            selected={answers.willingnessToContinue} disabled={pending}
            onSelect={willingnessToContinue => setAnswers(current => ({ ...current, willingnessToContinue }))} />
          {pending ? <Text accessibilityRole="alert" style={styles.text}>Sending feedback…</Text> : null}
          {status === "error" ? (
            <Text accessibilityRole="alert" style={styles.text}>Feedback could not be sent. Try again or skip.</Text>
          ) : null}
          <Pressable accessibilityRole="button" accessibilityState={{ disabled: sendDisabled, busy: pending }}
            disabled={sendDisabled} onPress={() => void sendFeedback()}
            style={[styles.action, styles.send, sendDisabled && styles.disabled]}>
            <Text style={styles.sendText}>Send feedback</Text>
          </Pressable>
          <Pressable accessibilityRole="button" accessibilityState={{ disabled: pending }}
            disabled={pending} onPress={skipFeedback} style={[styles.action, pending && styles.disabled]}>
            <Text style={styles.text}>Skip feedback</Text>
          </Pressable>
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.md, padding: spacing.md },
  title: { color: palette.ink, fontSize: 22, fontWeight: "800" },
  text: { color: palette.ink, fontSize: 16 },
  action: { minHeight: 48, padding: spacing.sm, alignItems: "center", justifyContent: "center" },
  send: { backgroundColor: palette.primary, borderRadius: radii.small },
  sendText: { color: palette.surface, fontSize: 16, fontWeight: "800" },
  disabled: { opacity: 0.6 },
});
