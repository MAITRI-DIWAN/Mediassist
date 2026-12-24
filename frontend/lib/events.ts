/** Tiny window-event bus: lets any button open the AI assistant (optionally with a first message). */
export const OPEN_ASSISTANT = "mediassist:open-assistant";

export function openAssistant(message?: string) {
  window.dispatchEvent(new CustomEvent(OPEN_ASSISTANT, { detail: { message } }));
}
