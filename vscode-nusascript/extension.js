"use strict";

const vscode = require("vscode");
const {
  getCompletions,
  getHover,
  getSignatureHelp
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

function activate(context) {
  const selector = { language: "nusascript", scheme: "file" };
  const selectorUntitled = { language: "nusascript", scheme: "untitled" };
  const selectors = [selector, selectorUntitled];

  const completionProvider = vscode.languages.registerCompletionItemProvider(
    selectors,
    {
      provideCompletionItems(document, position) {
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
    " "
  );

  const hoverProvider = vscode.languages.registerHoverProvider(selectors, {
    provideHover(document, position) {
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
      provideSignatureHelp(document, position) {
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

  context.subscriptions.push(
    completionProvider,
    hoverProvider,
    signatureProvider
  );
}

function deactivate() {}

module.exports = { activate, deactivate };
