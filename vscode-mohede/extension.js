"use strict";

const vscode = require("vscode");
const { spawn } = require("child_process");
const fs = require("fs");
const pathMod = require("path");
const {
  getCompletions,
  getHover,
  getSignatureHelp,
  analyzeDiagnostics,
  findDefinition,
  RESERVED_VAR_NAMES
} = require("./languageData");

const KIND_MAP = {
  Keyword: vscode.CompletionItemKind.Keyword,
  Snippet: vscode.CompletionItemKind.Snippet,
  Module: vscode.CompletionItemKind.Module,
  Function: vscode.CompletionItemKind.Function,
  Method: vscode.CompletionItemKind.Method,
  Property: vscode.CompletionItemKind.Property,
  Variable: vscode.CompletionItemKind.Variable,
  Constant: vscode.CompletionItemKind.Constant,
  Class: vscode.CompletionItemKind.Class,
  TypeParameter: vscode.CompletionItemKind.TypeParameter
};

const SEVERITY_MAP = {
  Error: vscode.DiagnosticSeverity.Error,
  Warning: vscode.DiagnosticSeverity.Warning,
  Information: vscode.DiagnosticSeverity.Information
};

// ---------------------------------------------------------------------------
// Klien Mohede Language Server (sub-perintah `mohede lsp`, JSON-RPC stdio).
// Bila server tidak ditemukan/gagal, provider turun ke mesin lokal
// languageData.js yang sudah ada (fallback mulus).
// ---------------------------------------------------------------------------
class MohedeServerClient {
  constructor(onDiagnostics) {
    this.proc = null;
    this.buffer = Buffer.alloc(0);
    this.pending = new Map();
    this.nextId = 1;
    this.connected = false;
    this.onDiagnostics = onDiagnostics;
    this.output = null;
    this._opened = new Set();
  }

  _findScript(document) {
    const candidates = [];
    if (process.env.MOHEDE_CLI_PATH) candidates.push(process.env.MOHEDE_CLI_PATH);
    for (const folder of vscode.workspace.workspaceFolders || []) {
      candidates.push(pathMod.join(folder.uri.fsPath, "mohede.py"));
    }
    candidates.push(pathMod.join(__dirname, "..", "mohede.py"));
    candidates.push(pathMod.join(__dirname, "..", "..", "mohede.py"));
    if (document && document.uri && document.uri.fsPath) {
      candidates.push(pathMod.join(pathMod.dirname(document.uri.fsPath), "mohede.py"));
    }
    return candidates.find(p => fs.existsSync(p)) || null;
  }

  start(document) {
    if (this.proc) return true;
    const script = this._findScript(document);
    if (!script) return false;
    const python = process.platform === "win32" ? "python" : "python3";
    try {
      this.proc = spawn(python, [script, "lsp"], {
        cwd: pathMod.dirname(script),
        stdio: ["pipe", "pipe", "pipe"]
      });
    } catch (_e) {
      this.proc = null;
      return false;
    }
    this.proc.stderr.on("data", d => {
      if (this.output) this.output.append(String(d));
    });
    this.proc.stdout.on("data", d => this._onData(d));
    const resetProc = (reason) => {
      this.connected = false;
      this.proc = null;
      this._opened.clear();
      for (const [, p] of this.pending) {
        clearTimeout(p.timer);
        p.reject(new Error(reason));
      }
      this.pending.clear();
    };
    this.proc.on("error", (err) => {
      if (this.output) this.output.appendLine(`Mohede LSP gagal dijalankan: ${err.message}`);
      resetProc("Mohede LSP gagal dijalankan");
    });
    this.proc.on("exit", () => resetProc("Mohede LSP berhenti"));
    this.connected = true;
    const folders = (vscode.workspace.workspaceFolders || []).map(f => ({
      uri: f.uri.toString(), name: f.name
    }));
    this.request("initialize", {
      processId: process.pid,
      rootUri: folders.length ? folders[0].uri : null,
      capabilities: { textDocument: {} },
      workspaceFolders: folders
    }).then(() => this.notify("initialized", {})).catch(() => {});
    return true;
  }

  stop() {
    const proc = this.proc;
    this.connected = false;
    this.proc = null;
    this._opened.clear();
    for (const [, p] of this.pending) {
      clearTimeout(p.timer);
      p.reject(new Error("Mohede LSP dihentikan"));
    }
    this.pending.clear();
    if (proc) {
      try {
        if (proc.stdin && proc.stdin.writable) {
          const shutdownBody = JSON.stringify({ jsonrpc: "2.0", id: this.nextId++, method: "shutdown", params: null });
          const exitBody = JSON.stringify({ jsonrpc: "2.0", method: "exit" });
          proc.stdin.write(
            `Content-Length: ${Buffer.byteLength(shutdownBody)}\r\n\r\n${shutdownBody}` +
            `Content-Length: ${Buffer.byteLength(exitBody)}\r\n\r\n${exitBody}`
          );
        }
      } catch (_e) { /* abaikan error penutupan pipa */ }
      try { proc.kill(); } catch (_e) { /* proses sudah berhenti */ }
    }
  }

  _send(obj) {
    if (!this.proc || !this.proc.stdin || !this.proc.stdin.writable) return;
    const body = JSON.stringify(obj);
    try {
      this.proc.stdin.write(
        `Content-Length: ${Buffer.byteLength(body)}\r\n\r\n${body}`);
    } catch (_e) { /* pipa sudah ditutup */ }
  }

  request(method, params) {
    return new Promise((resolve, reject) => {
      if (!this.proc) { reject(new Error("LSP tidak jalan")); return; }
      const id = this.nextId++;
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error("Timeout Mohede LSP"));
      }, 3000);
      this.pending.set(id, { resolve, reject, timer });
      this._send({ jsonrpc: "2.0", id, method, params });
    });
  }

  async call(method, params) {
    if (!this.proc) return null;
    try { return await this.request(method, params); }
    catch (_e) { return null; }
  }

  notify(method, params) {
    this._send({ jsonrpc: "2.0", method, params });
  }

  _onData(chunk) {
    this.buffer = Buffer.concat([this.buffer, chunk]);
    for (;;) {
      const headerEnd = this.buffer.indexOf("\r\n\r\n");
      if (headerEnd < 0) return;
      const header = this.buffer.slice(0, headerEnd).toString("ascii");
      const m = header.match(/Content-Length:\s*(\d+)/i);
      if (!m) {
        this.buffer = this.buffer.slice(headerEnd + 4);
        continue;
      }
      const len = parseInt(m[1], 10);
      if (this.buffer.length < headerEnd + 4 + len) return;
      const body = this.buffer
        .slice(headerEnd + 4, headerEnd + 4 + len).toString("utf-8");
      this.buffer = this.buffer.slice(headerEnd + 4 + len);
      let msg;
      try { msg = JSON.parse(body); } catch (_e) { continue; }
      this._handle(msg);
    }
  }

  _handle(msg) {
    if (msg.id !== undefined && this.pending.has(msg.id)) {
      const p = this.pending.get(msg.id);
      this.pending.delete(msg.id);
      clearTimeout(p.timer);
      if (msg.error) p.reject(new Error(msg.error.message || "LSP error"));
      else p.resolve(msg.result);
      return;
    }
    if (msg.method === "textDocument/publishDiagnostics" &&
        this.onDiagnostics) {
      this.onDiagnostics(msg.params);
    }
  }
}

function lspRange(vscodeApi, r) {
  return new vscodeApi.Range(
    r.start.line, r.start.character, r.end.line, r.end.character);
}

function lspEditToWorkspaceEdit(vscodeApi, edit) {
  const we = new vscodeApi.WorkspaceEdit();
  if (edit && edit.changes) {
    for (const [uri, edits] of Object.entries(edit.changes)) {
      for (const e of edits || []) {
        we.replace(vscodeApi.Uri.parse(uri), lspRange(vscodeApi, e.range), e.newText);
      }
    }
  }
  return we;
}

let activeServerClient = null;

function activate(context) {
  const selector = { language: "mohede", scheme: "file" };
  const selectorUntitled = { language: "mohede", scheme: "untitled" };
  const selectors = [selector, selectorUntitled];

  // Real-Time Syntax & Semantic Diagnostics (v1.1.0)
  const diagnosticCollection = vscode.languages.createDiagnosticCollection("mohede");

  const lspOutput = vscode.window.createOutputChannel("Mohede LSP");
  activeServerClient = new MohedeServerClient((params) => {
    if (!params || !params.uri) return;
    let uri;
    try { uri = vscode.Uri.parse(params.uri); } catch (_e) { return; }
    const diags = (params.diagnostics || []).map(d => {
      const range = lspRange(vscode, d.range);
      const sev = [vscode.DiagnosticSeverity.Error,
        vscode.DiagnosticSeverity.Warning,
        vscode.DiagnosticSeverity.Information,
        vscode.DiagnosticSeverity.Hint][(d.severity || 1) - 1] ??
        vscode.DiagnosticSeverity.Error;
      const diag = new vscode.Diagnostic(range, d.message, sev);
      diag.source = d.source || "Mohede LSP";
      return diag;
    });
    diagnosticCollection.set(uri, diags);
  });
  activeServerClient.output = lspOutput;

  function refreshDiagnostics(document) {
    if (!document || document.languageId !== "mohede") return;
    if (activeServerClient) {
      if (!activeServerClient.proc) activeServerClient.start(document);
      if (activeServerClient.proc) {
        const uri = document.uri.toString();
        if (activeServerClient._opened.has(uri)) {
          activeServerClient.notify("textDocument/didChange", {
            textDocument: { uri, version: document.version },
            contentChanges: [{ text: document.getText() }]
          });
        } else {
          activeServerClient._opened.add(uri);
          activeServerClient.notify("textDocument/didOpen", {
            textDocument: {
              uri, languageId: document.languageId,
              version: document.version, text: document.getText()
            }
          });
        }
        return;
      }
    }
    const issues = analyzeDiagnostics(document.getText());
    const diags = issues.map(issue => {
      const lineIdx = Math.max(0, Math.min(issue.line, document.lineCount - 1));
      const lineLen = document.lineAt(lineIdx).text.length;
      const startCol = Math.max(0, Math.min(issue.startCol || 0, lineLen));
      const endCol = Math.max(startCol + 1, Math.min(issue.endCol || lineLen, lineLen));
      const range = new vscode.Range(lineIdx, startCol, lineIdx, Math.max(startCol, endCol));
      const d = new vscode.Diagnostic(
        range,
        issue.message,
        SEVERITY_MAP[issue.severity] ?? vscode.DiagnosticSeverity.Error
      );
      d.source = "Mohede";
      return d;
    });
    diagnosticCollection.set(document.uri, diags);
  }

  for (const doc of vscode.workspace.textDocuments) {
    refreshDiagnostics(doc);
  }

  const onOpen = vscode.workspace.onDidOpenTextDocument(refreshDiagnostics);
  const onChange = vscode.workspace.onDidChangeTextDocument(e => refreshDiagnostics(e.document));
  const onSave = vscode.workspace.onDidSaveTextDocument(refreshDiagnostics);
  const onClose = vscode.workspace.onDidCloseTextDocument(doc => {
    if (activeServerClient && activeServerClient.proc) {
      activeServerClient._opened.delete(doc.uri.toString());
      activeServerClient.notify("textDocument/didClose", {
        textDocument: { uri: doc.uri.toString() }
      });
    }
    diagnosticCollection.delete(doc.uri);
  });

  const completionProvider = vscode.languages.registerCompletionItemProvider(
    selectors,
    {
      async provideCompletionItems(document, position) {
        if (activeServerClient && activeServerClient.proc) {
          const remote = await activeServerClient.call(
            "textDocument/completion", {
              textDocument: { uri: document.uri.toString() },
              position: { line: position.line, character: position.character }
            });
          if (remote && remote.length) {
            return remote.map(entry => {
              const label = typeof entry.label === "string" ?
                entry.label : entry.label.label;
              // LSP CompletionItemKind adalah 1-based, VS Code CompletionItemKind 0-based.
              const vsKind = typeof entry.kind === "number" ?
                Math.max(0, entry.kind - 1) :
                vscode.CompletionItemKind.Text;
              const item = new vscode.CompletionItem(label, vsKind);
              if (entry.detail) item.detail = entry.detail;
              if (entry.documentation) {
                item.documentation = new vscode.MarkdownString(
                  entry.documentation.value || entry.documentation);
              }
              return item;
            });
          }
        }
        const linePrefix = document
          .lineAt(position)
          .text.slice(0, position.character);
        const rawItems = getCompletions(document.getText(), linePrefix);
        return rawItems.map(entry => {
          const item = new vscode.CompletionItem(
            entry.label,
            KIND_MAP[entry.kind] ?? vscode.CompletionItemKind.Text
          );
          item.detail = entry.detail;
          if (entry.documentation) {
            item.documentation = new vscode.MarkdownString(entry.documentation);
          }
          if (entry.filterText) {
            item.filterText = entry.filterText;
          }
          if (entry.sortText) {
            item.sortText = entry.sortText;
          }
          if (entry.isSnippet) {
            item.insertText = new vscode.SnippetString(entry.insertText);
          } else if (entry.insertText) {
            item.insertText = entry.insertText;
          }
          return item;
        });
      }
    },
    ".",
    ":",
    " ",
    "@"
  );

  const hoverProvider = vscode.languages.registerHoverProvider(selectors, {
    async provideHover(document, position) {
      if (activeServerClient && activeServerClient.proc) {
        const remote = await activeServerClient.call(
          "textDocument/hover", {
            textDocument: { uri: document.uri.toString() },
            position: { line: position.line, character: position.character }
          });
        if (remote && remote.contents) {
          const md = new vscode.MarkdownString(
            remote.contents.value || "");
          md.isTrusted = false;
          return new vscode.Hover(md);
        }
      }
      const lineText = document.lineAt(position).text;
      const result = getHover(document.getText(), lineText, position.character);
      if (!result) return null;
      const md = new vscode.MarkdownString(result.markdown);
      md.isTrusted = false;
      return new vscode.Hover(md);
    }
  });

  const signatureProvider = vscode.languages.registerSignatureHelpProvider(
    selectors,
    {
      async provideSignatureHelp(document, position) {
        if (activeServerClient && activeServerClient.proc) {
          const remote = await activeServerClient.call(
            "textDocument/signatureHelp", {
              textDocument: { uri: document.uri.toString() },
              position: { line: position.line, character: position.character }
            });
          if (remote && remote.signatures && remote.signatures.length) {
            const sigInfo = new vscode.SignatureInformation(
              remote.signatures[0].label,
              new vscode.MarkdownString(
                (remote.signatures[0].documentation || {}).value || ""));
            sigInfo.parameters = (remote.signatures[0].parameters || []).map(
              p => new vscode.ParameterInformation(p.label));
            const help = new vscode.SignatureHelp();
            help.signatures = [sigInfo];
            help.activeSignature = remote.activeSignature || 0;
            help.activeParameter = remote.activeParameter || 0;
            return help;
          }
        }
        const linePrefix = document
          .lineAt(position)
          .text.slice(0, position.character);
        const result = getSignatureHelp(document.getText(), linePrefix);
        if (!result) return null;
        const sigInfo = new vscode.SignatureInformation(
          result.label,
          new vscode.MarkdownString(result.documentation || "")
        );
        sigInfo.parameters = (result.parameters || []).map(
          p => new vscode.ParameterInformation(p)
        );
        const help = new vscode.SignatureHelp();
        help.signatures = [sigInfo];
        help.activeSignature = 0;
        help.activeParameter = Math.min(
          result.activeParameter || 0,
          Math.max(sigInfo.parameters.length - 1, 0)
        );
        return help;
      }
    },
    "(",
    ","
  );

  const definitionProvider = vscode.languages.registerDefinitionProvider(
    selectors,
    {
      async provideDefinition(document, position) {
        if (activeServerClient && activeServerClient.proc) {
          const remote = await activeServerClient.call(
            "textDocument/definition", {
              textDocument: { uri: document.uri.toString() },
              position: { line: position.line, character: position.character }
            });
          if (remote && remote.uri && remote.range) {
            return new vscode.Location(
              vscode.Uri.parse(remote.uri), lspRange(vscode, remote.range));
          }
        }
        const found = findDefinition(
          document.getText(), position.line, position.character);
        if (!found) return null;
        const range = new vscode.Range(
          found.line, found.startCol, found.line, found.endCol);
        return new vscode.Location(document.uri, range);
      }
    }
  );

  const codeActionProvider = vscode.languages.registerCodeActionProvider(
    selectors,
    {
      async provideCodeActions(document, range, context) {
        if (activeServerClient && activeServerClient.proc) {
          const startPos = range && range.start ?
            range.start : (range || { line: 0, character: 0 });
          const endPos = range && range.end ? range.end : startPos;
          const remote = await activeServerClient.call(
            "textDocument/codeAction", {
              textDocument: { uri: document.uri.toString() },
              range: {
                start: { line: startPos.line, character: startPos.character },
                end: { line: endPos.line, character: endPos.character }
              },
              context: {
                diagnostics: (context.diagnostics || []).map(d => ({
                  range: {
                    start: { line: d.range.start.line, character: d.range.start.character },
                    end: { line: d.range.end.line, character: d.range.end.character }
                  },
                  message: d.message, severity: d.severity, source: d.source
                }))
              }
            });
          if (remote && remote.length) {
            return remote.map(a => {
              const action = new vscode.CodeAction(
                a.title, vscode.CodeActionKind.QuickFix);
              if (a.edit) action.edit = lspEditToWorkspaceEdit(vscode, a.edit);
              if (a.diagnostics) action.diagnostics = context.diagnostics;
              return action;
            });
          }
        }
        const actions = [];
        for (const diag of context.diagnostics || []) {
          const msg = diag.message || "";
          const lineText = document.lineAt(
            Math.min(diag.range.start.line, document.lineCount - 1)).text;
          const makeAction = (title, edit) => {
            const action = new vscode.CodeAction(
              title, vscode.CodeActionKind.QuickFix);
            action.edit = edit;
            action.diagnostics = [diag];
            actions.push(action);
          };
          let m = msg.match(/Variabel '([^']+)' belum dideklarasikan/);
          if (m) {
            const edit = new vscode.WorkspaceEdit();
            edit.insert(document.uri, new vscode.Position(0, 0),
              `buat ${m[1]} = kosong\n`);
            makeAction(`Deklarasikan variabel '${m[1]}'`, edit);
            continue;
          }
          if (msg.includes("membutuhkan kata kunci 'kali'")) {
            const braceIdx = lineText.indexOf("{");
            if (braceIdx >= 0) {
              const edit = new vscode.WorkspaceEdit();
              edit.insert(document.uri,
                new vscode.Position(diag.range.start.line, braceIdx),
                " kali ");
              makeAction("Tambahkan 'kali' pada ulangi", edit);
            }
            continue;
          }
          if (msg.includes("membutuhkan kata kunci 'dari'")) {
            const braceIdx = lineText.indexOf("{");
            if (braceIdx >= 0) {
              const edit = new vscode.WorkspaceEdit();
              edit.insert(document.uri,
                new vscode.Position(diag.range.start.line, braceIdx),
                " dari koleksiBaru ");
              makeAction("Tambahkan 'dari koleksi' pada untuk setiap", edit);
            }
            continue;
          }
          if (msg.includes("kata kunci Mohede") &&
              msg.includes("tidak boleh dipakai")) {
            const word = document.getText(diag.range);
            if (word) {
              const edit = new vscode.WorkspaceEdit();
              edit.replace(document.uri, diag.range, `${word}_baru`);
              makeAction(`Ganti nama menjadi '${word}_baru'`, edit);
            }
          }
        }
        return actions;
      }
    },
    { providedCodeActionKinds: [vscode.CodeActionKind.QuickFix] }
  );

  const renameProvider = vscode.languages.registerRenameProvider(
    selectors,
    {
      async prepareRename(document, position) {
        if (activeServerClient && activeServerClient.proc) {
          const remote = await activeServerClient.call(
            "textDocument/prepareRename", {
              textDocument: { uri: document.uri.toString() },
              position: { line: position.line, character: position.character }
            });
          if (remote && remote.range) {
            return lspRange(vscode, remote.range);
          }
        }
        const wordRange = document.getWordRangeAtPosition(position);
        if (!wordRange) return null;
        const word = document.getText(wordRange);
        if (RESERVED_VAR_NAMES && RESERVED_VAR_NAMES.has(word)) return null;
        return wordRange;
      },
      async provideRenameEdits(document, position, newName) {
        if (activeServerClient && activeServerClient.proc) {
          const remote = await activeServerClient.call(
            "textDocument/rename", {
              textDocument: { uri: document.uri.toString() },
              position: { line: position.line, character: position.character },
              newName
            });
          if (remote) {
            return lspEditToWorkspaceEdit(vscode, remote);
          }
        }
        const wordRange = document.getWordRangeAtPosition(position);
        const edit = new vscode.WorkspaceEdit();
        if (!wordRange || !/^[A-Za-z_][\w$]*$/.test(newName || "") ||
            (RESERVED_VAR_NAMES && RESERVED_VAR_NAMES.has(newName))) {
          return edit;
        }
        const word = document.getText(wordRange);
        if (RESERVED_VAR_NAMES && RESERVED_VAR_NAMES.has(word)) return edit;
        const pattern = new RegExp(
          `(?<![\\w$.])${word.replace(/[$]/g, "\\$")}(?![\\w$])`, "g");
        const text = document.getText();
        let m;
        while ((m = pattern.exec(text)) !== null) {
          const before = text.slice(0, m.index);
          const lineNo = before.split("\n").length - 1;
          const col = m.index - (before.lastIndexOf("\n") + 1);
          edit.replace(document.uri,
            new vscode.Range(lineNo, col, lineNo, col + word.length),
            newName);
        }
        return edit;
      }
    }
  );

  context.subscriptions.push(
    diagnosticCollection,
    lspOutput,
    { dispose: () => { if (activeServerClient && activeServerClient.stop) activeServerClient.stop(); } },
    onOpen,
    onChange,
    onSave,
    onClose,
    completionProvider,
    hoverProvider,
    signatureProvider,
    definitionProvider,
    codeActionProvider,
    renameProvider
  );
}

function deactivate() {
  if (activeServerClient && activeServerClient.stop) {
    activeServerClient.stop();
  }
  activeServerClient = null;
}

function _setServerClientForTest(client) {
  activeServerClient = client;
}

module.exports = {
  activate,
  deactivate,
  MohedeServerClient,
  MohedeLspClient: MohedeServerClient,
  _setServerClientForTest
};
