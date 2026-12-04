import { tokenStore } from "./tokenStore";

const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ?? "http://localhost:8000/api/v1";

export type ConditionMode = "no_audio" | "fixed_speed" | "adaptive_audio";
export type WordTag = "correct" | "skipped" | "repeated" | "mispronounced" | "hesitation";

export interface Learner {
  id: string;
  display_name: string;
}

export interface AlignedWord {
  position: number;
  target_word: string | null;
  normalized_target: string | null;
  spoken_word: string | null;
  normalized_spoken: string | null;
  tag: WordTag;
  similarity: number;
  phonetic_match: boolean;
  is_hesitation: boolean;
  pause_before_ms: number | null;
}

export interface ScaffoldingAction {
  action: "slow_speed" | "replay_word" | "segment_sentence" | "syllable_hint";
  reason: string;
  message: string;
  target_word?: string;
  target_rate?: number;
  syllable_chunks: string[];
}

export interface SpeechAttempt {
  transcript: string;
  words: AlignedWord[];
  metrics: {
    words_attempted: number;
    words_correct: number;
    target_word_count: number;
    accuracy_score: number;
    wer_score: number;
    wcpm: number;
    hesitation_count: number;
    pause_count: number;
    total_pause_duration_ms: number;
  };
  scaffolding_actions: ScaffoldingAction[];
  next_speech_rate: number;
  encouraging_message: string;
}

export interface DifficultWord {
  id: string;
  word_text: string;
  error_count: number;
  replay_count: number;
  hesitation_count: number;
  practice_attempt_count: number;
  last_error_type: string | null;
  is_mastered: boolean;
}

export interface CompletedSession {
  session: {
    id: string;
    accuracy_score: number;
    wer_score: number;
    wcpm: number;
    hesitation_count: number;
    replay_count: number;
    total_duration_ms: number;
  };
  reading_session_ingest_payload: Record<string, unknown>;
}

interface LoginResponse {
  access_token: string;
  refresh_token: string;
}

interface ApiErrorBody {
  error?: { message?: string };
}

async function responseJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      if (body.error?.message) message = body.error.message;
    } catch {
      // Retain the status-based message for empty or non-JSON responses.
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

async function refreshAccessToken(): Promise<string | null> {
  const tokens = await tokenStore.read();
  if (!tokens) return null;
  const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: tokens.refreshToken }),
  });
  if (!response.ok) {
    await tokenStore.clear();
    return null;
  }
  const next = await responseJson<LoginResponse>(response);
  await tokenStore.write(next.access_token, next.refresh_token);
  return next.access_token;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<T> {
  const tokens = await tokenStore.read();
  const headers = new Headers(init.headers);
  if (tokens?.accessToken) headers.set("Authorization", `Bearer ${tokens.accessToken}`);
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  let response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  if (response.status === 401 && retry && tokens) {
    const accessToken = await refreshAccessToken();
    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
      response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
    }
  }
  if (response.status === 204) return undefined as T;
  return responseJson<T>(response);
}

export const speechApi = {
  async login(loginHandle: string, password: string): Promise<void> {
    const tokens = await request<LoginResponse>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ login_handle: loginHandle, password }),
      },
      false,
    );
    await tokenStore.write(tokens.access_token, tokens.refresh_token);
  },

  async logout(): Promise<void> {
    const tokens = await tokenStore.read();
    try {
      if (tokens) {
        await request<void>("/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh_token: tokens.refreshToken }),
        });
      }
    } finally {
      await tokenStore.clear();
    }
  },

  learners(): Promise<{ items: Learner[] }> {
    return request("/learners");
  },

  startSession(
    learnerId: string,
    targetText: string,
    conditionMode: ConditionMode,
    initialSpeechRate: number,
  ): Promise<{ id: string; target_word_count: number }> {
    return request(`/speech/learners/${learnerId}/sessions`, {
      method: "POST",
      body: JSON.stringify({
        target_text: targetText,
        condition_mode: conditionMode,
        initial_speech_rate: initialSpeechRate,
      }),
    });
  },

  attempt(
    learnerId: string,
    sessionId: string,
    body: Record<string, unknown> | FormData,
  ): Promise<SpeechAttempt> {
    return request(`/speech/learners/${learnerId}/sessions/${sessionId}/attempts`, {
      method: "POST",
      body: body instanceof FormData ? body : JSON.stringify(body),
    });
  },

  complete(learnerId: string, sessionId: string, totalDurationMs: number, replayCount: number) {
    return request<CompletedSession>(
      `/speech/learners/${learnerId}/sessions/${sessionId}/complete`,
      {
        method: "POST",
        body: JSON.stringify({
          total_duration_ms: totalDurationMs,
          replay_count: replayCount,
        }),
      },
    );
  },

  difficultWords(learnerId: string, allSessions = false): Promise<{ items: DifficultWord[] }> {
    const query = allSessions ? "?all_sessions=true" : "";
    return request(`/speech/learners/${learnerId}/difficult-words${query}`);
  },

  practiceWord(learnerId: string, wordId: string, transcript: string) {
    return request<{ accurate: boolean; is_mastered: boolean; message: string }>(
      `/speech/learners/${learnerId}/difficult-words/${wordId}/practice`,
      { method: "POST", body: JSON.stringify({ transcript }) },
    );
  },
};
