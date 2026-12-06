import { getOrCreateDeviceId } from "./deviceId";
import { apiFetch } from "./http";

export type AssistantHit = {
  kind: string;
  title: string;
  body: string;
  href?: string | null;
  action?: string | null;
};

export type AssistantSuggestion = { label: string; text: string };

export type AssistantReply = {
  hits: AssistantHit[];
  suggestions: AssistantSuggestion[];
  remaining_in_chat: number;
};

export function askAssistant(chatId: string, text: string): Promise<AssistantReply> {
  return apiFetch<AssistantReply>(
    "/assistant/ask",
    {
      method: "POST",
      headers: { "X-Device-Id": getOrCreateDeviceId() },
      body: JSON.stringify({ chat_id: chatId, text }),
    },
    { auth: false, requireAuth: false },
  );
}
