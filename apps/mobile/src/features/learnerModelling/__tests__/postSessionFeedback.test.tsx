import { act, fireEvent, render, screen } from "@testing-library/react-native";

import { PostSessionFeedbackPrompt } from "../screens/PostSessionFeedbackPrompt";

const FICTIONAL_RECEIPT = { id: "11111111-1111-4111-8111-111111111111" };
const OTHER_FICTIONAL_RECEIPT = { id: "22222222-2222-4222-8222-222222222222" };
const DIFFICULTY = "How hard was this reading?";
const COMFORT = "How comfortable did reading feel?";
const CONTINUE = "Would you like to read a little more now?";

const send = () => screen.getByRole("button", { name: "Send feedback" });
const skip = () => screen.getByRole("button", { name: "Skip feedback" });
const choice = (question: string, label: string) =>
  screen.getByRole("radio", { name: `${question}: ${label}` });

function setup() {
  const onSubmit = jest.fn<Promise<void>, [string, object]>().mockResolvedValue(undefined);
  const onSkip = jest.fn();
  const props = { sessionId: FICTIONAL_RECEIPT.id, onSubmit, onSkip };
  return { ...render(<PostSessionFeedbackPrompt {...props} />), props, onSubmit, onSkip };
}

it("offers all three questions with no preselected answers and blocks an empty submission", () => {
  const { onSubmit } = setup();
  for (const [question, choices] of [
    [DIFFICULTY, ["Easy", "In between", "Hard"]],
    [COMFORT, ["Comfortable", "In between", "Uncomfortable"]],
    [CONTINUE, ["Yes", "Maybe later", "No"]],
  ] as const) {
    expect(screen.getByRole("header", { name: question })).toBeOnTheScreen();
    for (const label of choices) {
      expect(choice(question, label).props.accessibilityState.checked).toBe(false);
    }
  }
  expect(screen.getAllByRole("radio")).toHaveLength(9);
  expect(send()).toBeDisabled();
  fireEvent.press(send());
  expect(onSubmit).not.toHaveBeenCalled();
});

it("submits only answered questions for the confirmed fictional session", async () => {
  const { onSubmit } = setup();
  fireEvent.press(choice(DIFFICULTY, "Hard"));
  fireEvent.press(choice(DIFFICULTY, "Easy"));
  fireEvent.press(choice(CONTINUE, "Maybe later"));
  expect(choice(DIFFICULTY, "Hard").props.accessibilityState.checked).toBe(false);
  expect(choice(DIFFICULTY, "Easy").props.accessibilityState.checked).toBe(true);

  fireEvent.press(send());
  expect(onSubmit).toHaveBeenCalledTimes(1);
  expect(onSubmit).toHaveBeenCalledWith(FICTIONAL_RECEIPT.id, {
    difficulty: "easy",
    willingnessToContinue: "maybe_later",
  });
  expect(await screen.findByText("Thanks for your feedback.")).toBeOnTheScreen();
});

it("skips without submitting even when an answer has been selected", () => {
  const { onSubmit, onSkip } = setup();
  fireEvent.press(choice(COMFORT, "Uncomfortable"));
  fireEvent.press(skip());
  expect(onSkip).toHaveBeenCalledTimes(1);
  expect(onSubmit).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("Feedback skipped.");
});

it("shows pending state and prevents duplicate actions until the callback completes", async () => {
  const { onSubmit, onSkip } = setup();
  let finish!: () => void;
  onSubmit.mockImplementation(() => new Promise<void>(resolve => { finish = resolve; }));
  fireEvent.press(choice(COMFORT, "Comfortable"));
  const button = send();
  act(() => {
    fireEvent.press(button);
    fireEvent.press(button);
  });
  expect(screen.getByRole("alert")).toHaveTextContent("Sending feedback…");
  expect(send()).toBeDisabled();
  expect(skip()).toBeDisabled();
  expect(choice(COMFORT, "Comfortable")).toBeDisabled();
  fireEvent.press(skip());
  expect(onSubmit).toHaveBeenCalledTimes(1);
  expect(onSkip).not.toHaveBeenCalled();
  await act(async () => finish());
  expect(screen.getByRole("alert")).toHaveTextContent("Thanks for your feedback.");
});

it("clears answers for a different session and ignores the previous session's late completion", async () => {
  const { props, rerender, onSubmit } = setup();
  let finish!: () => void;
  onSubmit.mockImplementationOnce(() => new Promise<void>(resolve => { finish = resolve; }));
  fireEvent.press(choice(DIFFICULTY, "Hard"));
  fireEvent.press(send());

  rerender(<PostSessionFeedbackPrompt {...props} sessionId={OTHER_FICTIONAL_RECEIPT.id} />);
  expect(choice(DIFFICULTY, "Hard").props.accessibilityState.checked).toBe(false);
  expect(send()).toBeDisabled();
  await act(async () => finish());
  expect(screen.queryByRole("alert")).toBeNull();
  fireEvent.press(choice(COMFORT, "In between"));
  fireEvent.press(send());
  expect(onSubmit).toHaveBeenLastCalledWith(OTHER_FICTIONAL_RECEIPT.id, { comfort: "in_between" });
  expect(await screen.findByText("Thanks for your feedback.")).toBeOnTheScreen();
});

it("keeps the answers available for retry without reporting success after a rejection", async () => {
  const { onSubmit } = setup();
  onSubmit.mockRejectedValueOnce(new Error("Test submission failure"));
  fireEvent.press(choice(CONTINUE, "No"));
  fireEvent.press(send());

  expect(await screen.findByText("Feedback could not be sent. Try again or skip.")).toBeOnTheScreen();
  expect(screen.queryByText("Thanks for your feedback.")).toBeNull();
  expect(choice(CONTINUE, "No").props.accessibilityState.checked).toBe(true);
  expect(send()).toBeEnabled();
  fireEvent.press(send());
  expect(await screen.findByText("Thanks for your feedback.")).toBeOnTheScreen();
  expect(onSubmit.mock.calls).toEqual([
    [FICTIONAL_RECEIPT.id, { willingnessToContinue: "no" }],
    [FICTIONAL_RECEIPT.id, { willingnessToContinue: "no" }],
  ]);
});
