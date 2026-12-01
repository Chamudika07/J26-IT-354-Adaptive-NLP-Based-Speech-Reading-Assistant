import { StatusBar } from "expo-status-bar";

import SpeechHomeScreen from "./features/speech/SpeechHomeScreen";

export default function App() {
  return (
    <>
      <StatusBar style="dark" />
      <SpeechHomeScreen />
    </>
  );
}
