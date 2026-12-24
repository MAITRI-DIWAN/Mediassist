export type ChatMsg = {
  id: number;
  role: "user" | "bot";
  text: string;
  agent?: string;
  handoff?: boolean;
};
