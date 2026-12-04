import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  ActivityIndicator,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import * as ExpoSpeech from "expo-speech";

import {
  type AlignedWord,
  type ConditionMode,
  type DifficultWord,
  type Learner,
  type ScaffoldingAction,
  type SpeechAttempt,
  speechApi,
} from "../../lib/api";
import { tokenStore } from "../../lib/tokenStore";

interface TimedWord {
  word: string;
  start_ms: number;
  end_ms: number;
}

interface CapturePayload {
  transcript: string;
  wordTimestamps: TimedWord[];
  pauseDurations: number[];
  audio?: Blob;
}

interface RecognitionResult {
  readonly isFinal: boolean;
  readonly length: number;
  readonly [index: number]: { readonly transcript: string };
}

interface RecognitionEvent extends Event {
  readonly resultIndex: number;
  readonly results: {
    readonly length: number;
    readonly [index: number]: RecognitionResult;
  };
}

interface Recognition extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: Event & { error?: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}

interface RecognitionConstructor {
  new (): Recognition;
}

interface BrowserVoice {
  name: string;
  lang: string;
  voiceURI: string;
}

interface SpeechWindow extends Window {
  SpeechRecognition?: RecognitionConstructor;
  webkitSpeechRecognition?: RecognitionConstructor;
}

const READING_SAMPLE =
  "Milo found a tiny blue door beneath the old apple tree. He took a deep breath and opened it slowly.";
const SPEED_OPTIONS = [0.65, 0.8, 1, 1.1, 1.25];
const MODE_OPTIONS: { value: ConditionMode; title: string; detail: string }[] = [
  { value: "no_audio", title: "No audio support", detail: "Read without a voice guide" },
  { value: "fixed_speed", title: "Fixed-speed audio", detail: "A steady voice at 1× speed" },
  {
    value: "adaptive_audio",
    title: "Adaptive audio",
    detail: "A voice guide that can adjust to your pace",
  },
];

function messageFrom(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

function wordsIn(text: string): string[] {
  return text.match(/\S+/g) ?? [];
}

function tokenIndexAt(text: string, charIndex: number): number {
  const before = text.slice(0, charIndex);
  return (before.match(/\S+/g) ?? []).length;
}

function originBaseUrl(): string {
  return (
    process.env.EXPO_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ?? "http://localhost:8000/api/v1"
  );
}

function ActionCard({ action, onReplay }: { action: ScaffoldingAction; onReplay: () => void }) {
  return (
    <View style={styles.actionCard} accessibilityLiveRegion="polite">
      <Text style={styles.actionTitle}>{action.action.replaceAll("_", " ")}</Text>
      <Text style={styles.bodyText}>{action.message}</Text>
      {action.syllable_chunks.length > 0 ? (
        <Text style={styles.syllables}>{action.syllable_chunks.join("  ·  ")}</Text>
      ) : null}
      {action.target_word ? (
        <Pressable
          accessibilityRole="button"
          onPress={onReplay}
          style={({ pressed }) => [styles.smallButton, pressed && styles.pressed]}
        >
          <Text style={styles.smallButtonText}>Hear “{action.target_word}”</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

export default function SpeechHomeScreen() {
  const [loginHandle, setLoginHandle] = useState("");
  const [password, setPassword] = useState("");
  const [isSignedIn, setIsSignedIn] = useState(false);
  const [learners, setLearners] = useState<Learner[]>([]);
  const [learnerId, setLearnerId] = useState("");
  const [passage, setPassage] = useState(READING_SAMPLE);
  const [condition, setCondition] = useState<ConditionMode>("adaptive_audio");
  const [speechRate, setSpeechRate] = useState(1);
  const [voices, setVoices] = useState<BrowserVoice[]>([]);
  const [voiceIndex, setVoiceIndex] = useState(0);
  const [highlightedWord, setHighlightedWord] = useState(-1);
  const [sessionId, setSessionId] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [captured, setCaptured] = useState<CapturePayload | null>(null);
  const [lastAttempt, setLastAttempt] = useState<SpeechAttempt | null>(null);
  const [completed, setCompleted] = useState<Awaited<
    ReturnType<typeof speechApi.complete>
  > | null>(null);
  const [difficultWords, setDifficultWords] = useState<DifficultWord[]>([]);
  const [showAllDifficultWords, setShowAllDifficultWords] = useState(false);
  const [practiceText, setPracticeText] = useState("");
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");
  const [replayCount, setReplayCount] = useState(0);
  const [useShortChunks, setUseShortChunks] = useState(false);
  const recognitionRef = useRef<Recognition | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const transcriptRef = useRef<string[]>([]);
  const timestampsRef = useRef<TimedWord[]>([]);
  const pausesRef = useRef<number[]>([]);
  const lastResultAtRef = useRef(0);
  const sessionStartedAtRef = useRef(0);
  const captureStartedAtRef = useRef(0);
  const replayCountRef = useRef(0);
  const submittedReplayCountRef = useRef(0);
  const capturePendingRef = useRef(false);
  const recognitionEndedRef = useRef(true);
  const recorderEndedRef = useRef(true);
  const pendingAudioRef = useRef<Blob | undefined>(undefined);

  const tokens = useMemo(() => wordsIn(passage), [passage]);
  const alignedTargetWords = useMemo(
    () => lastAttempt?.words.filter((word) => word.target_word !== null) ?? [],
    [lastAttempt],
  );
  const recognitionAvailable =
    Platform.OS === "web" &&
    typeof window !== "undefined" &&
    Boolean(
      (window as SpeechWindow).SpeechRecognition ||
        (window as SpeechWindow).webkitSpeechRecognition,
    );

  const loadLearners = useCallback(async () => {
    const result = await speechApi.learners();
    setLearners(result.items);
    setLearnerId((current) =>
      result.items.some((learner) => learner.id === current)
        ? current
        : (result.items[0]?.id ?? ""),
    );
    setIsSignedIn(true);
  }, []);

  useEffect(() => {
    let active = true;
    void tokenStore
      .read()
      .then(async (savedTokens) => {
        if (savedTokens && active) await loadLearners();
      })
      .catch((cause: unknown) => {
        if (active) setError(messageFrom(cause));
      });
    return () => {
      active = false;
      if (Platform.OS === "web" && typeof window !== "undefined") {
        window.speechSynthesis?.cancel();
      }
      if (recognitionRef.current && !recognitionEndedRef.current) {
        recognitionRef.current.stop();
      }
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, [loadLearners]);

  useEffect(() => {
    let active = true;
    if (!isSignedIn || !learnerId) {
      setDifficultWords([]);
      return () => {
        active = false;
      };
    }
    void speechApi
      .difficultWords(learnerId, showAllDifficultWords)
      .then((result) => {
        if (active) setDifficultWords(result.items);
      })
      .catch((cause: unknown) => {
        if (active) setError(messageFrom(cause));
      });
    return () => {
      active = false;
    };
  }, [isSignedIn, learnerId, sessionId, showAllDifficultWords]);

  useEffect(() => {
    if (Platform.OS === "web" && typeof window !== "undefined") {
      const readVoices = () => {
        const browserVoices = window.speechSynthesis
          .getVoices()
          .map((voice) => ({
            name: voice.name,
            lang: voice.lang,
            voiceURI: voice.voiceURI,
          }));
        setVoices(browserVoices);
      };
      readVoices();
      window.speechSynthesis.addEventListener("voiceschanged", readVoices);
      return () => window.speechSynthesis.removeEventListener("voiceschanged", readVoices);
    }

    void ExpoSpeech.getAvailableVoicesAsync()
      .then((nativeVoices) => {
        setVoices(
          nativeVoices.map((voice) => ({
            name: voice.name,
            lang: voice.language,
            voiceURI: voice.identifier,
          })),
        );
      })
      .catch((cause: unknown) => setError(messageFrom(cause)));
  }, []);

  const speakWord = useCallback(
    (word: string, options: { countReplay?: boolean; allowNoAudio?: boolean } = {}) => {
      if ((condition === "no_audio" && !options.allowNoAudio) || !word) return;
      if (options.countReplay !== false) {
        replayCountRef.current += 1;
        setReplayCount(replayCountRef.current);
      }
      if (Platform.OS === "web" && typeof window !== "undefined") {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(word);
        utterance.rate = condition === "fixed_speed" ? 1 : speechRate;
        const voice = voices[voiceIndex];
        if (voice) {
          utterance.voice =
            window.speechSynthesis.getVoices().find((item) => item.voiceURI === voice.voiceURI) ??
            null;
        }
        window.speechSynthesis.speak(utterance);
      } else {
        void ExpoSpeech.stop();
        ExpoSpeech.speak(word, {
          rate: condition === "fixed_speed" ? 1 : speechRate,
          voice: voices[voiceIndex]?.voiceURI,
        });
      }
    },
    [condition, speechRate, voiceIndex, voices],
  );

  const narratePassage = useCallback(
    (text = passage) => {
      if (condition === "no_audio") return;
      replayCountRef.current += 1;
      setReplayCount(replayCountRef.current);
      setHighlightedWord(0);
      if (Platform.OS === "web" && typeof window !== "undefined") {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.rate = condition === "fixed_speed" ? 1 : speechRate;
        const voice = voices[voiceIndex];
        if (voice) {
          utterance.voice =
            window.speechSynthesis.getVoices().find((item) => item.voiceURI === voice.voiceURI) ??
            null;
        }
        utterance.onboundary = (event) => {
          if (event.name === "word") setHighlightedWord(tokenIndexAt(text, event.charIndex));
        };
        utterance.onend = () => setHighlightedWord(-1);
        window.speechSynthesis.speak(utterance);
      } else {
        ExpoSpeech.speak(text, {
          rate: condition === "fixed_speed" ? 1 : speechRate,
          voice: voices[voiceIndex]?.voiceURI,
          onBoundary: (event: { charIndex: number; charLength: number }) =>
            setHighlightedWord(tokenIndexAt(text, event.charIndex)),
          onDone: () => setHighlightedWord(-1),
        });
      }
    },
    [condition, passage, speechRate, voiceIndex, voices],
  );

  const login = async () => {
    setError("");
    setIsBusy(true);
    try {
      await speechApi.login(loginHandle, password);
      setPassword("");
      await loadLearners();
    } catch (cause) {
      setError(messageFrom(cause));
    } finally {
      setIsBusy(false);
    }
  };

  const logout = async () => {
    let logoutMessage = "";
    try {
      await speechApi.logout();
    } catch (cause) {
      await tokenStore.clear();
      logoutMessage = `Signed out on this device. The server session could not be revoked: ${messageFrom(cause)}`;
    }
    if (recognitionRef.current && !recognitionEndedRef.current) {
      recognitionRef.current.stop();
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    capturePendingRef.current = false;
    if (Platform.OS === "web" && typeof window !== "undefined") {
      window.speechSynthesis?.cancel();
    }
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    recognitionRef.current = null;
    mediaRecorderRef.current = null;
    mediaStreamRef.current = null;
    setIsRecording(false);
    setIsSignedIn(false);
    setLearners([]);
    setLearnerId("");
    setSessionId("");
    setCompleted(null);
    setCaptured(null);
    setLastAttempt(null);
    setDifficultWords([]);
    setShowAllDifficultWords(false);
    setError(logoutMessage);
  };

  const beginSession = async () => {
    if (!learnerId || !passage.trim()) return;
    setError("");
    setFeedback("");
    setIsBusy(true);
    try {
      const session = await speechApi.startSession(
        learnerId,
        passage,
        condition,
        condition === "fixed_speed" ? 1 : speechRate,
      );
      setSessionId(session.id);
      setShowAllDifficultWords(false);
      setCompleted(null);
      setLastAttempt(null);
      setCaptured(null);
      setDifficultWords([]);
      setUseShortChunks(false);
      setReplayCount(0);
      replayCountRef.current = 0;
      submittedReplayCountRef.current = 0;
      sessionStartedAtRef.current = 0;
      setFeedback("Your reading space is ready. Press “Start reading” when you are ready.");
    } catch (cause) {
      setError(messageFrom(cause));
    } finally {
      setIsBusy(false);
    }
  };

  const onRecognitionResult = useCallback((event: RecognitionEvent) => {
    const now = Date.now();
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const result = event.results[index];
      if (!result.isFinal) continue;
      const phrase = result[0]?.transcript.trim();
      if (!phrase) continue;
      if (lastResultAtRef.current > 0) {
        const pause = now - lastResultAtRef.current;
        if (pause >= 250) pausesRef.current.push(pause);
      }
      lastResultAtRef.current = now;
      transcriptRef.current.push(phrase);
      const spokenWords = phrase.match(/[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?/g) ?? [];
      const estimatedStart = Math.max(
        0,
        now - captureStartedAtRef.current - spokenWords.length * 320,
      );
      spokenWords.forEach((word, wordIndex) => {
        const start = estimatedStart + wordIndex * 320;
        timestampsRef.current.push({ word, start_ms: start, end_ms: start + 300 });
      });
    }
  }, []);

  const finalizeCapture = useCallback(() => {
    if (
      !capturePendingRef.current ||
      !recognitionEndedRef.current ||
      !recorderEndedRef.current
    ) {
      return;
    }
    capturePendingRef.current = false;
    setCaptured({
      transcript: transcriptRef.current.join(" ").trim(),
      wordTimestamps: timestampsRef.current,
      pauseDurations: pausesRef.current,
      audio: pendingAudioRef.current,
    });
    pendingAudioRef.current = undefined;
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
  }, []);

  const startCapture = async () => {
    setError("");
    setCaptured(null);
    setLastAttempt(null);
    setFeedback("Listening. Take your time and read the passage aloud.");
    const startedAt = Date.now();
    captureStartedAtRef.current = startedAt;
    if (sessionStartedAtRef.current === 0) {
      sessionStartedAtRef.current = startedAt;
    }
    transcriptRef.current = [];
    timestampsRef.current = [];
    pausesRef.current = [];
    audioChunksRef.current = [];
    lastResultAtRef.current = 0;
    capturePendingRef.current = false;
    recognitionEndedRef.current = true;
    recorderEndedRef.current = true;
    pendingAudioRef.current = undefined;
    try {
      if (Platform.OS !== "web") {
        setError("Live microphone capture is available in the Expo Web version.");
        return;
      }
      const speechWindow = window as SpeechWindow;
      const RecognitionCtor =
        speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
      if (
        !RecognitionCtor &&
        navigator.mediaDevices?.getUserMedia &&
        typeof MediaRecorder !== "undefined"
      ) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaStreamRef.current = stream;
        const mimeType = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg"].find((type) =>
          MediaRecorder.isTypeSupported(type),
        );
        const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
        recorder.ondataavailable = (event) => {
          if (event.data.size > 0) audioChunksRef.current.push(event.data);
        };
        recorder.onstop = () => {
          const audio = new Blob(audioChunksRef.current, {
            type: recorder.mimeType || "audio/webm",
          });
          pendingAudioRef.current =
            capturePendingRef.current && audio.size > 0 ? audio : undefined;
          audioChunksRef.current = [];
          recorderEndedRef.current = true;
          finalizeCapture();
        };
        recorder.onerror = () => {
          setError("The audio recording stopped unexpectedly. Please try recording again.");
          recorderEndedRef.current = true;
          finalizeCapture();
        };
        mediaRecorderRef.current = recorder;
        recorderEndedRef.current = false;
        recorder.start(250);
      }

      if (RecognitionCtor) {
        const recognition = new RecognitionCtor();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = "en-US";
        recognition.onresult = onRecognitionResult;
        recognition.onerror = (event) => {
          setFeedback(
            `Speech recognition paused${event.error ? ` (${event.error})` : ""}. You can stop and try again.`,
          );
        };
        recognition.onend = () => {
          recognitionEndedRef.current = true;
          finalizeCapture();
        };
        recognitionRef.current = recognition;
        recognitionEndedRef.current = false;
        try {
          recognition.start();
        } catch (cause) {
          recognitionEndedRef.current = true;
          recognitionRef.current = null;
          throw cause;
        }
      } else if (!mediaRecorderRef.current) {
        setError("This browser does not support speech recognition or audio recording.");
        return;
      }
      setIsRecording(true);
    } catch (cause) {
      setError(
        messageFrom(cause).includes("Permission")
          ? "Please allow microphone access to record your reading."
          : messageFrom(cause),
      );
      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
      capturePendingRef.current = false;
      const recorder = mediaRecorderRef.current;
      if (recorder && recorder.state !== "inactive") recorder.stop();
      mediaRecorderRef.current = null;
    }
  };

  const stopCapture = () => {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    capturePendingRef.current = true;
    if (recognition && !recognitionEndedRef.current) recognition.stop();
    else recognitionEndedRef.current = true;
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.stop();
      mediaRecorderRef.current = null;
    }
    else recorderEndedRef.current = true;
    finalizeCapture();
    setIsRecording(false);
    setFeedback("Lovely effort. Review your words, then send your reading for feedback.");
  };

  const submitAttempt = async () => {
    if (!sessionId || !learnerId || !captured) return;
    setIsBusy(true);
    setError("");
    try {
      const duration = Math.max(0, Date.now() - captureStartedAtRef.current);
      let payload: Record<string, unknown> | FormData;
      const replayCountDelta = Math.max(
        0,
        replayCountRef.current - submittedReplayCountRef.current,
      );
      if (captured.transcript) {
        payload = {
          segment_text: passage,
          transcript: captured.transcript,
          word_timestamps: captured.wordTimestamps,
          pause_durations_ms: captured.pauseDurations,
          replay_count: replayCountDelta,
          duration_ms: duration,
        };
      } else if (captured.audio) {
        const formData = new FormData();
        formData.append("segment_text", passage);
        formData.append("replay_count", String(replayCountDelta));
        formData.append("duration_ms", String(duration));
        formData.append(
          "audio",
          captured.audio,
          captured.audio.type.includes("ogg") ? "reading.ogg" : "reading.webm",
        );
        payload = formData;
      } else {
        throw new Error("No speech was captured. Please try recording again.");
      }
      const attempt = await speechApi.attempt(learnerId, sessionId, payload);
      submittedReplayCountRef.current += replayCountDelta;
      setLastAttempt(attempt);
      setCaptured(null);
      setFeedback(attempt.encouraging_message);
      for (const action of attempt.scaffolding_actions) {
        if (action.action === "slow_speed" && condition === "adaptive_audio") {
          setSpeechRate(Math.max(0.65, Math.min(1.25, action.target_rate ?? speechRate)));
        }
        if (action.action === "segment_sentence") setUseShortChunks(true);
      }
      const replayAction = attempt.scaffolding_actions.find(
        (action) => action.action === "replay_word" && action.target_word,
      );
      if (replayAction?.target_word) {
        speakWord(replayAction.target_word, { countReplay: false });
      }
      const difficult = await speechApi.difficultWords(learnerId, showAllDifficultWords);
      setDifficultWords(difficult.items);
    } catch (cause) {
      setError(messageFrom(cause));
    } finally {
      setIsBusy(false);
    }
  };

  const finishSession = async () => {
    if (!sessionId || !learnerId) return;
    setIsBusy(true);
    setError("");
    try {
      const result = await speechApi.complete(
        learnerId,
        sessionId,
        Math.max(0, Date.now() - sessionStartedAtRef.current),
        Math.max(0, replayCountRef.current - submittedReplayCountRef.current),
      );
      setCompleted(result);
      const words = await speechApi.difficultWords(learnerId, showAllDifficultWords);
      setDifficultWords(words.items);
    } catch (cause) {
      setError(messageFrom(cause));
    } finally {
      setIsBusy(false);
    }
  };

  const beginWordPractice = (word: DifficultWord) => {
    if (!recognitionAvailable) {
      speakWord(word.word_text, { countReplay: false, allowNoAudio: true });
      return;
    }
    const speechWindow = window as SpeechWindow;
    const RecognitionCtor =
      speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
    if (!RecognitionCtor) return;
    const recognition = new RecognitionCtor();
    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.onresult = (event) => {
      const text = event.results[0]?.[0]?.transcript.trim() ?? "";
      setPracticeText(text);
      if (text) {
        void speechApi
          .practiceWord(learnerId, word.id, text)
          .then((result) => {
            setFeedback(result.message);
            if (result.is_mastered) {
              setDifficultWords((current) => current.filter((item) => item.id !== word.id));
            }
          })
          .catch((cause: unknown) => setError(messageFrom(cause)));
      }
    };
    recognition.onerror = (event) =>
      setError(`Could not hear that word${event.error ? ` (${event.error})` : ""}. Try once more.`);
    try {
      recognition.start();
      speakWord(word.word_text, { countReplay: false, allowNoAudio: true });
    } catch (cause) {
      setError(messageFrom(cause));
    }
  };

  const renderReaderWord = (word: string, index: number) => {
    const aligned = alignedTargetWords[index];
    const displayTag =
      aligned?.is_hesitation && aligned.tag === "correct" ? "hesitation" : aligned?.tag;
    const color = displayTag ? tagColors[displayTag] : undefined;
    return (
      <Text
        key={`${index}-${word}`}
        accessibilityRole="text"
        onPress={() => {
          const target = aligned?.target_word ?? word.replace(/[^\w'-]/g, "");
          if (target) speakWord(target);
        }}
        style={[
          styles.readerWord,
          highlightedWord === index && styles.currentWord,
          color ? { color } : null,
        ]}
      >
        {word}{" "}
      </Text>
    );
  };

  const renderFeedbackWord = (word: AlignedWord, index: number) => {
    const spoken = word.spoken_word ?? "not read";
    const target = word.target_word;
    const displayTag = word.is_hesitation && word.tag === "correct" ? "hesitation" : word.tag;
    const label =
      displayTag === "correct"
        ? `${target}, nice reading`
        : displayTag === "mispronounced"
          ? `${target}, try it again`
          : displayTag === "skipped"
            ? `${target}, not read yet`
            : displayTag === "hesitation"
              ? `${target}, take your time`
              : `${spoken}, extra word`;
    return (
      <Pressable
        key={`${index}-${label}`}
        accessibilityRole="button"
        accessibilityLabel={label}
        onPress={() => target && speakWord(target)}
        style={[
          styles.wordChip,
          { backgroundColor: tagBackgrounds[displayTag], borderColor: tagColors[displayTag] },
        ]}
      >
        <Text style={[styles.wordChipText, { color: tagColors[displayTag] }]}>
          {target ?? spoken}
          {word.is_hesitation ? "  ·  pause" : ""}
        </Text>
      </Pressable>
    );
  };

  const currentVoice = voices[voiceIndex];
  const voiceLabel = currentVoice
    ? `${currentVoice.name}${currentVoice.lang ? ` · ${currentVoice.lang}` : ""}`
    : "Default device voice";

  if (!isSignedIn) {
    return (
      <ScrollView contentContainerStyle={styles.centered}>
        <View style={styles.loginCard}>
          <Text style={styles.eyebrow}>READ TOGETHER</Text>
          <Text style={styles.title}>A calm place to practice reading</Text>
          <Text style={styles.bodyText}>
            Sign in with your learning account. Your teacher or family member can help you choose
            a reading passage.
          </Text>
          <TextInput
            accessibilityLabel="Login name"
            autoCapitalize="none"
            onChangeText={setLoginHandle}
            placeholder="Login name"
            style={styles.input}
            value={loginHandle}
          />
          <TextInput
            accessibilityLabel="Password"
            onChangeText={setPassword}
            placeholder="Password"
            secureTextEntry
            style={styles.input}
            value={password}
          />
          {error ? <Text style={styles.error}>{error}</Text> : null}
          <PrimaryButton disabled={isBusy || !loginHandle || !password} onPress={login}>
            {isBusy ? "Signing in…" : "Sign in"}
          </PrimaryButton>
          <Text style={styles.privacyNote}>
            Reading audio is only sent when needed for transcription. This is a prototype; follow
            your school or family’s privacy guidance.
          </Text>
        </View>
      </ScrollView>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.page}>
      <View style={styles.topBar}>
        <View>
          <Text style={styles.eyebrow}>READ TOGETHER</Text>
          <Text style={styles.brand}>Your reading nook</Text>
        </View>
        <Pressable accessibilityRole="button" onPress={() => void logout()} style={styles.linkButton}>
          <Text style={styles.linkText}>Sign out</Text>
        </Pressable>
      </View>

      <View style={styles.layout}>
        <View style={styles.mainColumn}>
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Who is reading today?</Text>
            {learners.length === 0 ? (
              <Text style={styles.bodyText}>
                No learner profile is linked to this account yet. Ask your teacher or family member
                to connect one.
              </Text>
            ) : (
              <View style={styles.choiceRow}>
                {learners.map((learner) => (
                  <ChoiceButton
                    key={learner.id}
                    selected={learner.id === learnerId}
                    onPress={() => setLearnerId(learner.id)}
                  >
                    {learner.display_name}
                  </ChoiceButton>
                ))}
              </View>
            )}
          </View>

          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Choose your reading space</Text>
            <Text style={styles.eyebrow}>RESEARCH MODE</Text>
            <View style={styles.modeList}>
              {MODE_OPTIONS.map((option) => (
                <Pressable
                  accessibilityRole="radio"
                  accessibilityState={{ checked: condition === option.value }}
                  disabled={Boolean(sessionId)}
                  key={option.value}
                  onPress={() => setCondition(option.value)}
                  style={[
                    styles.modeOption,
                    condition === option.value && styles.modeSelected,
                    Boolean(sessionId) && styles.disabledButton,
                  ]}
                >
                  <View style={styles.radioOuter}>
                    {condition === option.value ? <View style={styles.radioInner} /> : null}
                  </View>
                  <View style={styles.modeWords}>
                    <Text style={styles.modeTitle}>{option.title}</Text>
                    <Text style={styles.modeDetail}>{option.detail}</Text>
                  </View>
                </Pressable>
              ))}
            </View>
            {condition !== "no_audio" ? (
              <>
                <Text style={styles.controlLabel}>Voice · {voiceLabel}</Text>
                {voices.length > 1 ? (
                  <View style={styles.choiceRow}>
                    <ChoiceButton
                      disabled={Boolean(sessionId)}
                      onPress={() => setVoiceIndex((voiceIndex + voices.length - 1) % voices.length)}
                    >
                      Previous voice
                    </ChoiceButton>
                    <ChoiceButton
                      disabled={Boolean(sessionId)}
                      onPress={() => setVoiceIndex((voiceIndex + 1) % voices.length)}
                    >
                      Next voice
                    </ChoiceButton>
                  </View>
                ) : null}
                <Text style={styles.controlLabel}>
                  Voice speed · {condition === "fixed_speed" ? "1× (fixed)" : `${speechRate}×`}
                </Text>
                <View style={styles.choiceRow}>
                  {SPEED_OPTIONS.map((rate) => (
                    <ChoiceButton
                      disabled={condition === "fixed_speed" || Boolean(sessionId)}
                      key={rate}
                      selected={speechRate === rate && condition === "adaptive_audio"}
                      onPress={() => setSpeechRate(rate)}
                    >
                      {rate}×
                    </ChoiceButton>
                  ))}
                </View>
              </>
            ) : null}
          </View>

          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Pick a short passage</Text>
            <TextInput
              accessibilityLabel="Reading passage"
              editable={!sessionId}
              multiline
              onChangeText={setPassage}
              placeholder="Paste or type a reading passage"
              style={[styles.input, styles.passageInput]}
              textAlignVertical="top"
              value={passage}
            />
            <Text style={styles.privacyNote}>
              Use only text approved for your learner. Passages are stored with the reading session.
            </Text>
            <PrimaryButton
              disabled={isBusy || !learnerId || !passage.trim() || Boolean(sessionId)}
              onPress={() => void beginSession()}
            >
              {isBusy ? "Getting your space ready…" : "Start a reading session"}
            </PrimaryButton>
          </View>

          {sessionId && !completed ? (
            <View style={styles.readerCard}>
              <View style={styles.readerHeading}>
                <View>
                  <Text style={styles.eyebrow}>YOUR PASSAGE</Text>
                  <Text style={styles.sectionTitle}>Read at your own pace</Text>
                </View>
                <Text style={styles.wordCount}>{tokens.length} words</Text>
              </View>
              <View style={styles.readerText}>
                {useShortChunks
                  ? tokens.map((word, index) => (
                      <Text key={`${index}-${word}`}>
                        {renderReaderWord(word, index)}
                        {(index + 1) % 5 === 0 ? "\n" : ""}
                      </Text>
                    ))
                  : tokens.map(renderReaderWord)}
              </View>
              <View style={styles.choiceRow}>
                {condition !== "no_audio" ? (
                  <PrimaryButton onPress={() => narratePassage()}>
                    {highlightedWord >= 0 ? "Read along" : "Hear the passage"}
                  </PrimaryButton>
                ) : null}
                {!isRecording ? (
                  <PrimaryButton
                    disabled={isBusy || Boolean(captured)}
                    onPress={() => void startCapture()}
                  >
                    Start reading aloud
                  </PrimaryButton>
                ) : (
                  <PrimaryButton onPress={stopCapture} variant="stop">
                    Finish reading
                  </PrimaryButton>
                )}
              </View>
              <Text style={styles.helperText}>
                {recognitionAvailable
                  ? "Your browser listens for words and pauses. A temporary recording is only used if speech recognition is unavailable."
                  : "Your browser records this reading temporarily so the speech service can transcribe it."}
              </Text>
              {captured ? (
                <View style={styles.captureCard}>
                  <Text style={styles.captureTitle}>Ready to send your reading</Text>
                  {captured.transcript ? (
                    <Text style={styles.bodyText}>“{captured.transcript}”</Text>
                  ) : (
                    <Text style={styles.bodyText}>Audio recording ready for transcription.</Text>
                  )}
                  <Text style={styles.helperText}>
                    Replay taps: {replayCount} · pauses noticed: {captured.pauseDurations.length}
                  </Text>
                  <PrimaryButton disabled={isBusy} onPress={() => void submitAttempt()}>
                    {isBusy ? "Checking your reading…" : "Get reading feedback"}
                  </PrimaryButton>
                </View>
              ) : null}
              {lastAttempt ? (
                <View style={styles.feedbackCard} accessibilityLiveRegion="polite">
                  <Text style={styles.sectionTitle}>{lastAttempt.encouraging_message}</Text>
                  <View style={styles.choiceRow}>
                    {lastAttempt.words.map(renderFeedbackWord)}
                  </View>
                  <View style={styles.metricRow}>
                    <Metric label="Accuracy" value={`${Math.round(lastAttempt.metrics.accuracy_score * 100)}%`} />
                    <Metric label="Words right" value={`${lastAttempt.metrics.words_correct}`} />
                    <Metric label="Pauses" value={`${lastAttempt.metrics.hesitation_count}`} />
                  </View>
                  {lastAttempt.scaffolding_actions.map((action, index) => (
                    <ActionCard
                      action={action}
                      key={`${action.action}-${index}`}
                      onReplay={() => action.target_word && speakWord(action.target_word)}
                    />
                  ))}
                  <PrimaryButton disabled={isBusy} onPress={() => void finishSession()}>
                    {isBusy ? "Finishing…" : "Finish session"}
                  </PrimaryButton>
                </View>
              ) : null}
              {feedback ? <Text style={styles.encouragement}>{feedback}</Text> : null}
            </View>
          ) : null}

          {completed ? (
            <View style={styles.card} accessibilityLiveRegion="polite">
              <Text style={styles.eyebrow}>SESSION COMPLETE</Text>
              <Text style={styles.title}>You showed up and gave it a try.</Text>
              <View style={styles.metricRow}>
                <Metric label="Accuracy" value={`${Math.round(completed.session.accuracy_score * 100)}%`} />
                <Metric label="WCPM" value={`${completed.session.wcpm}`} />
                <Metric label="WER" value={`${Math.round(completed.session.wer_score * 100)}%`} />
                <Metric
                  label="Hesitations / replays"
                  value={`${completed.session.hesitation_count} / ${completed.session.replay_count}`}
                />
              </View>
              <Text style={styles.controlLabel}>Component 4 reading-session handoff</Text>
              <Text selectable style={styles.payload}>
                {JSON.stringify(completed.reading_session_ingest_payload, null, 2)}
              </Text>
              <PrimaryButton
                onPress={() => {
                  setSessionId("");
                  setCompleted(null);
                  setLastAttempt(null);
                  setFeedback("");
                }}
              >
                Read another passage
              </PrimaryButton>
            </View>
          ) : null}
        </View>

        <View style={styles.sideColumn}>
          <View style={styles.sideCard}>
            <Text style={styles.sectionTitle}>Word practice</Text>
            <Text style={styles.bodyText}>
              {showAllDifficultWords
                ? "Unmastered words from all of this learner’s reading sessions."
                : "Unmastered words from the most recent reading session."}
            </Text>
            <Pressable
              accessibilityRole="button"
              onPress={() => setShowAllDifficultWords((current) => !current)}
              style={styles.linkButton}
            >
              <Text style={styles.linkText}>
                {showAllDifficultWords ? "Show most recent session" : "Show all sessions"}
              </Text>
            </Pressable>
            {difficultWords.length === 0 ? (
              <Text style={styles.helperText}>No practice words to show right now.</Text>
            ) : (
              difficultWords.map((word) => (
                <View key={word.id} style={styles.drillRow}>
                  <View style={styles.drillWord}>
                    <Text style={styles.drillTitle}>{word.word_text}</Text>
                    <Text style={styles.helperText}>
                      {word.error_count} reading {word.error_count === 1 ? "miss" : "misses"} ·{" "}
                      {word.practice_attempt_count} practice{" "}
                      {word.practice_attempt_count === 1 ? "try" : "tries"}
                    </Text>
                  </View>
                  <Pressable
                    accessibilityRole="button"
                    onPress={() => beginWordPractice(word)}
                    style={styles.smallButton}
                  >
                    <Text style={styles.smallButtonText}>
                      {recognitionAvailable ? "Say it" : "Hear it"}
                    </Text>
                  </Pressable>
                </View>
              ))
            )}
            {practiceText ? (
              <Text style={styles.helperText}>I heard: “{practiceText}”</Text>
            ) : null}
          </View>
          <View style={styles.sideCard}>
            <Text style={styles.sectionTitle}>A few helpful notes</Text>
            <Text style={styles.helperText}>
              • Words light up as the voice guide reads.{'\n'}
              • Tap a word to hear it again.{'\n'}
              • You can take a break whenever you need one.
            </Text>
            <Text style={styles.privacyNote}>
              This learning prototype is not a diagnosis tool. Ask a trusted grown-up before
              sharing a real reading or recording.
            </Text>
          </View>
        </View>
      </View>

      {error ? (
        <View style={styles.errorBanner} accessibilityLiveRegion="assertive">
          <Text style={styles.error}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={() => setError("")}>
            <Text style={styles.dismiss}>Dismiss</Text>
          </Pressable>
        </View>
      ) : null}
      {isBusy ? <ActivityIndicator color="#46684d" style={styles.spinner} /> : null}
      <Text style={styles.footer}>
        API: {originBaseUrl()} · Microphone access works on localhost or HTTPS.
      </Text>
    </ScrollView>
  );
}

const tagColors: Record<AlignedWord["tag"], string> = {
  correct: "#276846",
  mispronounced: "#8a5412",
  skipped: "#8a5412",
  repeated: "#554d77",
  hesitation: "#305f76",
};

const tagBackgrounds: Record<AlignedWord["tag"], string> = {
  correct: "#e5f1e7",
  mispronounced: "#fff0d6",
  skipped: "#fff0d6",
  repeated: "#eeeaf7",
  hesitation: "#e4f0f3",
};

function PrimaryButton({
  children,
  disabled = false,
  onPress,
  variant = "primary",
}: {
  children: ReactNode;
  disabled?: boolean;
  onPress: () => void;
  variant?: "primary" | "stop";
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.primaryButton,
        variant === "stop" && styles.stopButton,
        disabled && styles.disabledButton,
        pressed && !disabled && styles.pressed,
      ]}
    >
      <Text style={styles.primaryButtonText}>{children}</Text>
    </Pressable>
  );
}

function ChoiceButton({
  children,
  disabled = false,
  onPress,
  selected = false,
}: {
  children: ReactNode;
  disabled?: boolean;
  onPress: () => void;
  selected?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected, disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.choiceButton,
        selected && styles.choiceSelected,
        disabled && styles.disabledButton,
        pressed && !disabled && styles.pressed,
      ]}
    >
      <Text style={styles.choiceText}>{children}</Text>
    </Pressable>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.metric}>
      <Text style={styles.metricValue}>{value}</Text>
      <Text style={styles.metricLabel}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  page: {
    alignItems: "center",
    backgroundColor: "#f8f2e7",
    flexGrow: 1,
    padding: 24,
    paddingBottom: 52,
  },
  centered: {
    alignItems: "center",
    backgroundColor: "#f8f2e7",
    flexGrow: 1,
    justifyContent: "center",
    padding: 24,
  },
  topBar: {
    alignItems: "center",
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 26,
    maxWidth: 1180,
    width: "100%",
  },
  layout: {
    alignItems: "flex-start",
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 20,
    justifyContent: "center",
    maxWidth: 1180,
    width: "100%",
  },
  mainColumn: { flex: 1, gap: 18, minWidth: 320, maxWidth: 760 },
  sideColumn: { gap: 18, maxWidth: 360, minWidth: 280, width: "100%" },
  card: {
    backgroundColor: "#fffdf8",
    borderColor: "#e8dfd1",
    borderRadius: 22,
    borderWidth: 1,
    gap: 14,
    padding: 22,
    shadowColor: "#554c40",
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
  },
  sideCard: {
    backgroundColor: "#f0eee3",
    borderColor: "#e1ddcf",
    borderRadius: 20,
    borderWidth: 1,
    gap: 12,
    padding: 20,
  },
  loginCard: {
    backgroundColor: "#fffdf8",
    borderColor: "#e8dfd1",
    borderRadius: 24,
    borderWidth: 1,
    gap: 16,
    maxWidth: 480,
    padding: 32,
    width: "100%",
  },
  readerCard: {
    backgroundColor: "#fffaf0",
    borderColor: "#e9ddc9",
    borderRadius: 24,
    borderWidth: 1,
    gap: 18,
    padding: 26,
  },
  readerHeading: {
    alignItems: "center",
    flexDirection: "row",
    justifyContent: "space-between",
  },
  readerText: {
    backgroundColor: "#fffdf8",
    borderColor: "#efe7d9",
    borderRadius: 18,
    borderWidth: 1,
    flexDirection: "row",
    flexWrap: "wrap",
    padding: 24,
  },
  readerWord: {
    color: "#292d2a",
    fontFamily: 'OpenDyslexic, "Trebuchet MS", Arial, sans-serif',
    fontSize: 24,
    letterSpacing: 0.55,
    lineHeight: 43,
  },
  currentWord: {
    backgroundColor: "#f6df92",
    borderRadius: 5,
    color: "#292d2a",
    fontWeight: "700",
  },
  eyebrow: {
    color: "#52735b",
    fontSize: 12,
    fontWeight: "800",
    letterSpacing: 1.7,
  },
  brand: {
    color: "#273b2c",
    fontFamily: 'OpenDyslexic, "Trebuchet MS", Arial, sans-serif',
    fontSize: 23,
    fontWeight: "700",
    marginTop: 4,
  },
  title: {
    color: "#263c2d",
    fontFamily: 'OpenDyslexic, "Trebuchet MS", Arial, sans-serif',
    fontSize: 29,
    fontWeight: "700",
    lineHeight: 39,
  },
  sectionTitle: {
    color: "#2b3d30",
    fontFamily: 'OpenDyslexic, "Trebuchet MS", Arial, sans-serif',
    fontSize: 20,
    fontWeight: "700",
    lineHeight: 29,
  },
  bodyText: {
    color: "#454a45",
    fontFamily: 'OpenDyslexic, "Trebuchet MS", Arial, sans-serif',
    fontSize: 15,
    letterSpacing: 0.2,
    lineHeight: 25,
  },
  helperText: { color: "#60675f", fontSize: 13, lineHeight: 21 },
  privacyNote: { color: "#72766d", fontSize: 12, lineHeight: 19 },
  input: {
    backgroundColor: "#ffffff",
    borderColor: "#d8d5cb",
    borderRadius: 12,
    borderWidth: 1,
    color: "#26352a",
    fontFamily: 'OpenDyslexic, "Trebuchet MS", Arial, sans-serif',
    fontSize: 16,
    minHeight: 50,
    paddingHorizontal: 15,
    paddingVertical: 13,
  },
  passageInput: { minHeight: 132, lineHeight: 26 },
  modeList: { gap: 10 },
  modeOption: {
    alignItems: "center",
    backgroundColor: "#ffffff",
    borderColor: "#e1ded5",
    borderRadius: 14,
    borderWidth: 1,
    flexDirection: "row",
    gap: 12,
    padding: 13,
  },
  modeSelected: { backgroundColor: "#eef4ec", borderColor: "#69866d" },
  radioOuter: {
    alignItems: "center",
    borderColor: "#59705d",
    borderRadius: 10,
    borderWidth: 2,
    height: 20,
    justifyContent: "center",
    width: 20,
  },
  radioInner: { backgroundColor: "#52775a", borderRadius: 5, height: 10, width: 10 },
  modeWords: { flex: 1, gap: 3 },
  modeTitle: { color: "#303c32", fontSize: 15, fontWeight: "700" },
  modeDetail: { color: "#656b64", fontSize: 13 },
  choiceRow: { alignItems: "center", flexDirection: "row", flexWrap: "wrap", gap: 9 },
  choiceButton: {
    alignItems: "center",
    backgroundColor: "#fff",
    borderColor: "#d4d8cf",
    borderRadius: 11,
    borderWidth: 1,
    justifyContent: "center",
    minHeight: 42,
    paddingHorizontal: 14,
    paddingVertical: 9,
  },
  choiceSelected: { backgroundColor: "#e7f0e5", borderColor: "#618067" },
  choiceText: { color: "#35463a", fontSize: 14, fontWeight: "600" },
  controlLabel: { color: "#454c45", fontSize: 14, fontWeight: "700", marginTop: 3 },
  primaryButton: {
    alignItems: "center",
    backgroundColor: "#416b4b",
    borderRadius: 13,
    justifyContent: "center",
    minHeight: 48,
    paddingHorizontal: 19,
    paddingVertical: 12,
  },
  stopButton: { backgroundColor: "#8b503b" },
  primaryButtonText: { color: "#fff", fontSize: 15, fontWeight: "700", textAlign: "center" },
  disabledButton: { opacity: 0.48 },
  pressed: { opacity: 0.75 },
  linkButton: { padding: 10 },
  linkText: { color: "#416b4b", fontSize: 14, fontWeight: "700" },
  wordCount: { color: "#72766d", fontSize: 13 },
  captureCard: {
    backgroundColor: "#f3f5ec",
    borderColor: "#dce6d6",
    borderRadius: 16,
    borderWidth: 1,
    gap: 11,
    padding: 17,
  },
  captureTitle: { color: "#385d40", fontSize: 16, fontWeight: "700" },
  feedbackCard: {
    backgroundColor: "#f4f3ea",
    borderColor: "#e7e4d7",
    borderRadius: 18,
    borderWidth: 1,
    gap: 16,
    padding: 18,
  },
  wordChip: { borderRadius: 11, borderWidth: 1, paddingHorizontal: 11, paddingVertical: 8 },
  wordChipText: { fontSize: 14, fontWeight: "700" },
  metricRow: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  metric: {
    backgroundColor: "#fffdf8",
    borderColor: "#e6e2d8",
    borderRadius: 13,
    borderWidth: 1,
    flexGrow: 1,
    minWidth: 95,
    padding: 13,
  },
  metricValue: { color: "#34543b", fontSize: 21, fontWeight: "800" },
  metricLabel: { color: "#6b7068", fontSize: 12, lineHeight: 17, marginTop: 4 },
  actionCard: {
    backgroundColor: "#fffdf8",
    borderColor: "#e1ddcf",
    borderRadius: 14,
    borderWidth: 1,
    gap: 8,
    padding: 14,
  },
  actionTitle: { color: "#465f49", fontSize: 13, fontWeight: "800", textTransform: "capitalize" },
  smallButton: {
    alignSelf: "flex-start",
    backgroundColor: "#e8efe5",
    borderRadius: 9,
    paddingHorizontal: 11,
    paddingVertical: 8,
  },
  smallButtonText: { color: "#3d6647", fontSize: 13, fontWeight: "700" },
  syllables: { color: "#665e80", fontSize: 16, fontWeight: "700", letterSpacing: 1.5 },
  encouragement: {
    color: "#3d6647",
    fontFamily: 'OpenDyslexic, "Trebuchet MS", Arial, sans-serif',
    fontSize: 17,
    fontWeight: "700",
    lineHeight: 26,
  },
  drillRow: {
    alignItems: "center",
    borderBottomColor: "#dedaCF",
    borderBottomWidth: 1,
    flexDirection: "row",
    gap: 10,
    justifyContent: "space-between",
    paddingVertical: 12,
  },
  drillWord: { flex: 1, gap: 3 },
  drillTitle: { color: "#394a3b", fontSize: 16, fontWeight: "700" },
  actionCardText: { color: "#434a43", fontSize: 14, lineHeight: 21 },
  payload: {
    backgroundColor: "#f1f0e9",
    borderRadius: 12,
    color: "#475249",
    fontFamily: "monospace",
    fontSize: 11,
    lineHeight: 17,
    maxHeight: 280,
    overflow: "scroll",
    padding: 14,
  },
  error: { color: "#8a3c31", fontSize: 14, lineHeight: 21 },
  errorBanner: {
    alignItems: "center",
    backgroundColor: "#fae8e1",
    borderRadius: 13,
    flexDirection: "row",
    gap: 14,
    justifyContent: "space-between",
    marginTop: 18,
    maxWidth: 1180,
    padding: 14,
    width: "100%",
  },
  dismiss: { color: "#783b30", fontSize: 13, fontWeight: "700" },
  spinner: { marginTop: 12 },
  footer: { color: "#82847c", fontSize: 11, marginTop: 24, textAlign: "center" },
});
