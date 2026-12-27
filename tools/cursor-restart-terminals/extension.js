const vscode = require("vscode");
const fs = require("fs");
const path = require("path");

const BOTS = [
  {
    label: "BravePrivate",
    names: ["BravePrivate", "Brave Private", "RebetKiller · Brave Private bot :9224"],
    cmd: ".\\tools\\rp.ps1",
  },
  {
    label: "Brave",
    names: ["Brave", "RebetKiller · Brave bot :9223"],
    cmd: ".\\tools\\rb.ps1",
  },
  {
    label: "Chrome",
    names: ["Chrome", "RebetKiller · Chrome bot :9222"],
    cmd: ".\\tools\\rc.ps1",
  },
  {
    label: "Vivaldi",
    names: ["Vivaldi", "RebetKiller · Vivaldi bot :9225"],
    cmd: ".\\tools\\rv.ps1",
  },
  {
    label: "Edge",
    names: ["Edge", "Microsoft Edge", "RebetKiller · Edge bot :9226"],
    cmd: ".\\tools\\re.ps1",
  },
];

function findTerminal(candidates) {
  const terminals = vscode.window.terminals;
  for (const want of candidates) {
    const exact = terminals.find((terminal) => terminal.name === want);
    if (exact) {
      return exact;
    }
  }
  for (const want of candidates) {
    const lowered = want.toLowerCase();
    const match = terminals.find((terminal) => terminal.name.toLowerCase() === lowered);
    if (match) {
      return match;
    }
  }
  return null;
}

function writeAck(root, payload) {
  const runs = path.join(root, "runs");
  if (!fs.existsSync(runs)) {
    fs.mkdirSync(runs, { recursive: true });
  }
  fs.writeFileSync(path.join(runs, "restart_terminals.ack.json"), JSON.stringify(payload, null, 2));
}

async function restartAll(root) {
  const sent = [];
  const missing = [];
  for (const bot of BOTS) {
    const terminal = findTerminal(bot.names);
    if (!terminal) {
      missing.push(bot.label);
      continue;
    }
    terminal.show(true);
    terminal.sendText(bot.cmd, true);
    sent.push({ tab: terminal.name, cmd: bot.cmd });
  }
  writeAck(root, {
    ok: missing.length === 0,
    sent,
    missing,
    terminals: vscode.window.terminals.map((terminal) => terminal.name),
  });
}

function activate(context) {
  const folder = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0];
  if (!folder) {
    return;
  }
  const root = folder.uri.fsPath;
  const requestPath = path.join(root, "runs", "restart_terminals.request");

  const runIfRequested = () => {
    if (!fs.existsSync(requestPath)) {
      return;
    }
    try {
      fs.unlinkSync(requestPath);
    } catch (err) {
      return;
    }
    restartAll(root);
  };

  const watcher = vscode.workspace.createFileSystemWatcher(
    new vscode.RelativePattern(folder, "runs/restart_terminals.request")
  );
  watcher.onDidCreate(runIfRequested);
  watcher.onDidChange(runIfRequested);
  context.subscriptions.push(watcher);

  const timer = setInterval(runIfRequested, 400);
  context.subscriptions.push({ dispose: () => clearInterval(timer) });

  context.subscriptions.push(
    vscode.commands.registerCommand("rebetkiller.restartAllBots", () => restartAll(root))
  );

  runIfRequested();
}

function deactivate() {}

module.exports = { activate, deactivate };
