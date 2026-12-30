// The factory's extension in every pi run (runner/pi.py, ADR 70). Two jobs:
// - the limits OpenCode's permissions set: only the commands the job may run, one at a time, and
//   no file outside the repository, nor git's own;
// - the run's log on stdout, as the events `opencode run --format json` streams, so everything
//   that reads an attempt (runner/local_model.py) reads one format.
import { readFileSync, realpathSync, writeSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join, resolve, sep } from "node:path";

const COMMANDS = JSON.parse(process.env.SOFTFIELD_COMMANDS || "[]"); // the prefixes it may run
const SHELL_TIMEOUT = 1200; // seconds, as OpenCode's in runner/local_model.py: check-all is long
const THOUGHT = 500; // characters of thinking written at a time, so a loop shows as it happens
const NAMES = { ls: "list", find: "glob" }; // pi's tools by OpenCode's names
const FILES = ["read", "edit", "write", "ls", "find", "grep"];

const inside = (path, root) => path === root || path.startsWith(root + sep);

// Where a path really is: its links followed, for as much of it as exists
const real = (path) => {
  try {
    return realpathSync(path);
  } catch {
    const up = dirname(path);
    return up === path ? path : join(real(up), basename(path));
  }
};

// The file a tool would open: pi drops a leading @, reads ~ as the home folder, and takes a
// file:// address
const opened = (path, root) => {
  let p = path.replace(/[\u00A0\u2000-\u200A\u202F\u205F\u3000]/g, " ").trim().replace(/^@/, "");
  if (/^file:/i.test(p)) return null;
  if (p === "~" || p.startsWith("~/")) p = join(homedir(), p.slice(1));
  return resolve(root, p);
};

// Why a tool call is refused, or "" when it may run
export function refusal(tool, input, root, commands) {
  if (tool === "bash") {
    const c = String(input.command ?? "").trim();
    const known = commands.some((p) => c === p || c.startsWith(p + " "));
    if (known && !/[|;&<>`\n\r]|\$\(/.test(c)) return "";
    return `Refused: only these commands may run, one at a time, with no pipes or redirections: ${commands.join(", ")}. Use read, grep, find and ls to look at files.`;
  }
  if (!FILES.includes(tool)) return `Refused: ${tool} isn't available here.`;
  if (typeof input.path !== "string" || !input.path) return "";
  const home = real(root), asked = opened(input.path, root);
  const path = asked && real(asked);
  if (!path || !inside(path, home)) return "Refused: outside the repository.";
  const git = join(home, ".git");
  if ((tool === "edit" || tool === "write") && inside(path, git)) return "Refused: git's own files.";
  return "";
}

// One finished tool call, as OpenCode's event says it
export function toolPart(name, id, input, result, isError, lines) {
  const output = (result?.content ?? []).filter((c) => c.type === "text").map((c) => c.text).join("\n");
  const { path, ...rest } = input ?? {};
  // A command that ran and failed is completed, as in OpenCode: only a refused one is an error
  const failed = isError && (name !== "bash" || output.startsWith("Refused:"));
  return {
    type: "tool",
    tool: NAMES[name] ?? name,
    callID: id,
    state: {
      status: failed ? "error" : "completed",
      input: path === undefined ? rest : { filePath: path, ...rest },
      ...(failed ? { error: output } : { output }),
      ...(lines ? { metadata: { totalLines: lines } } : {}),
    },
  };
}

// A step's tokens. pi counts thinking in the output; OpenCode apart.
export function stepTokens(usage) {
  const reasoning = usage?.reasoning ?? 0;
  return {
    input: usage?.input ?? 0,
    output: Math.max((usage?.output ?? 0) - reasoning, 0),
    reasoning,
    cache: { read: usage?.cacheRead ?? 0, write: usage?.cacheWrite ?? 0 },
  };
}

export default function (pi) {
  const root = process.cwd();
  const inputs = new Map();
  let session = "", step = 0, thought = "";

  // Past pi's own stdout, which it keeps for the answer
  const write = (type, part) => {
    let rest = Buffer.from(JSON.stringify({ type, timestamp: Date.now(), sessionID: session, part }) + "\n");
    while (rest.length) {
      try {
        rest = rest.subarray(writeSync(1, rest));
      } catch (error) {
        if (error.code !== "EAGAIN") throw error;
      }
    }
  };
  const think = () => {
    if (thought) write("reasoning", { type: "reasoning", messageID: step, text: thought });
    thought = "";
  };

  pi.on("session_start", (_event, ctx) => {
    session = ctx.sessionManager.getSessionId();
  });
  pi.on("message_start", (event) => {
    if (event.message.role !== "assistant") return;
    step += 1;
    write("step_start", { type: "step-start" });
  });
  pi.on("message_update", (event) => {
    const said = event.assistantMessageEvent;
    if (said.type !== "thinking_delta") return;
    thought += said.delta;
    if (thought.length >= THOUGHT) think();
  });
  pi.on("message_end", (event) => {
    if (event.message.role !== "assistant") return;
    think();
    const text = event.message.content.filter((c) => c.type === "text").map((c) => c.text).join("");
    if (text) write("text", { type: "text", text });
    write("step_finish", { type: "step-finish", reason: event.message.stopReason, tokens: stepTokens(event.message.usage) });
  });
  pi.on("session_compact", () => write("compaction", { type: "compaction" }));
  pi.on("tool_call", (event) => {
    const reason = refusal(event.toolName, event.input ?? {}, root, COMMANDS);
    if (reason) return { block: true, reason };
    if (event.toolName === "bash") event.input.timeout = SHELL_TIMEOUT;
  });
  pi.on("tool_execution_start", (event) => {
    inputs.set(event.toolCallId, event.args);
  });
  pi.on("tool_execution_end", (event) => {
    const input = inputs.get(event.toolCallId) ?? {};
    inputs.delete(event.toolCallId);
    let lines = 0;
    if (event.toolName === "read" && !event.isError) {
      try {
        lines = readFileSync(opened(input.path, root), "utf8").replace(/\n$/, "").split("\n").length;
      } catch {
        // gone since, or no text: its length isn't known
      }
    }
    write("tool_use", toolPart(event.toolName, event.toolCallId, input, event.result, event.isError, lines));
  });
}
