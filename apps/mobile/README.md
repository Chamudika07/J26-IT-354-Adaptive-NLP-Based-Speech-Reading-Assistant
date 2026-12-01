# Read Together

Expo + React Native Web prototype for Component 3 Guided Oral Reading and
Pronunciation Practice.

## Run on Expo Web

```powershell
cd apps\mobile
npm install
$env:EXPO_PUBLIC_API_BASE_URL = "http://localhost:8000/api/v1"
npm run web
```

`EXPO_PUBLIC_API_BASE_URL` is public client configuration, not a credential. The
backend must be running and configured with the Expo Web origin in `CORS_ORIGINS`.
Microphone capture requires localhost or HTTPS, and the browser will ask for
permission.

## Prototype capabilities

- Sign in through the shared backend and select an authorized learner.
- Choose no-audio, fixed-speed, or adaptive-audio reading conditions.
- Narrate passages with word highlighting, selectable voices, and voice speed.
- Capture browser speech recognition with MediaRecorder as a transcription fallback;
  submit transcript timestamps, detected pauses, and replay counts to Component 3.
- Review aligned word feedback, adaptive actions, session metrics, and the
  Component 4 handoff payload.
- Practice unmastered words with Web Speech Recognition.

On native iOS/Android, tokens use Expo SecureStore. In the web prototype, tokens use
`localStorage` where available with a memory-only fallback. Browser local storage is
readable by JavaScript on the page and is not equivalent to native secure storage;
do not use this prototype with real learner credentials until the web authentication
storage policy has received security review. Audio remains in memory and is only
uploaded when browser speech recognition did not return a transcript.

The UI prefers an installed OpenDyslexic font and falls back to system readable
fonts; spacing and line height remain generous without downloading fonts.
