import { Platform } from "react-native";

const ACCESS_TOKEN_KEY = "speech_access_token";
const REFRESH_TOKEN_KEY = "speech_refresh_token";
const memoryTokens = new Map<string, string>();

function browserStorage(): Storage | null {
  if (Platform.OS !== "web" || typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

async function get(key: string): Promise<string | null> {
  if (Platform.OS === "web") {
    try {
      return browserStorage()?.getItem(key) ?? memoryTokens.get(key) ?? null;
    } catch {
      return memoryTokens.get(key) ?? null;
    }
  }
  const secureStore = await import("expo-secure-store");
  return secureStore.getItemAsync(key);
}

async function set(key: string, value: string): Promise<void> {
  if (Platform.OS === "web") {
    memoryTokens.set(key, value);
    try {
      browserStorage()?.setItem(key, value);
    } catch {
      // The in-memory copy still supports this page if browser storage is blocked.
    }
    return;
  }
  const secureStore = await import("expo-secure-store");
  await secureStore.setItemAsync(key, value);
}

async function remove(key: string): Promise<void> {
  if (Platform.OS === "web") {
    memoryTokens.delete(key);
    try {
      browserStorage()?.removeItem(key);
    } catch {
      // Clearing in-memory state is sufficient when browser storage is unavailable.
    }
    return;
  }
  const secureStore = await import("expo-secure-store");
  await secureStore.deleteItemAsync(key);
}

export const tokenStore = {
  async read(): Promise<{ accessToken: string; refreshToken: string } | null> {
    const [accessToken, refreshToken] = await Promise.all([
      get(ACCESS_TOKEN_KEY),
      get(REFRESH_TOKEN_KEY),
    ]);
    return accessToken && refreshToken ? { accessToken, refreshToken } : null;
  },

  async write(accessToken: string, refreshToken: string): Promise<void> {
    await Promise.all([
      set(ACCESS_TOKEN_KEY, accessToken),
      set(REFRESH_TOKEN_KEY, refreshToken),
    ]);
  },

  async clear(): Promise<void> {
    await Promise.all([remove(ACCESS_TOKEN_KEY), remove(REFRESH_TOKEN_KEY)]);
  },
};
