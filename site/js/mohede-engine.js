// Client-side Mohede 3.0.0 Playground Engine
// Supports:
//   1. `profil aplikasi` subset (curly-brace + Gaya Kertas syntax, lexical scope,
//      functions/lambdas/recursion, lists/maps, cocokkan, coba/tangkap, safety guards)
//   2. `profil inti` static ABI layout & pastikan_kompilasi inspector (x86-64)
//   3. UTF-8 safe URL-hash codec (#kode=...)

const SCALAR_ABI = {
  u8: { size: 1, align: 1 },
  i8: { size: 1, align: 1 },
  logika: { size: 1, align: 1 },
  bool: { size: 1, align: 1 },
  u16: { size: 2, align: 2 },
  i16: { size: 2, align: 2 },
  u32: { size: 4, align: 4 },
  i32: { size: 4, align: 4 },
  f32: { size: 4, align: 4 },
  u64: { size: 8, align: 8 },
  i64: { size: 8, align: 8 },
  bulat: { size: 8, align: 8 },
  usize: { size: 8, align: 8 },
  isize: { size: 8, align: 8 },
  f64: { size: 8, align: 8 },
  pecahan: { size: 8, align: 8 },
  teks: { size: 16, align: 8 },
  kosong: { size: 0, align: 1 },
  tak_kembali: { size: 0, align: 1 },
};

const KEYWORDS = new Map([
  ['buat', 'LET'], ['let', 'LET'], ['var', 'LET'], ['variabel', 'LET'],
  ['tetap', 'CONST'], ['const', 'CONST'], ['konstanta', 'CONST'],
  ['tugas', 'FN'], ['fungsi', 'FN'], ['fn', 'FN'], ['func', 'FN'], ['function', 'FN'],
  ['jika', 'IF'], ['if', 'IF'],
  ['selainnya', 'ELSE'], ['selain', 'ELSE'], ['else', 'ELSE'],
  ['selama', 'WHILE'], ['saat', 'WHILE'], ['while', 'WHILE'],
  ['untuk', 'FOR'], ['for', 'FOR'], ['setiap', 'SETIAP'],
  ['ulangi', 'REPEAT'], ['kali', 'KALI'],
  ['dari', 'IN'], ['dalam', 'IN'], ['in', 'IN'],
  ['kembalikan', 'RETURN'], ['return', 'RETURN'],
  ['berhenti', 'BREAK'], ['break', 'BREAK'],
  ['lanjut', 'CONTINUE'], ['continue', 'CONTINUE'],
  ['coba', 'TRY'], ['tangkap', 'CATCH'],
  ['cocokkan', 'MATCH'],
  ['benar', 'TRUE'], ['true', 'TRUE'],
  ['salah', 'FALSE'], ['false', 'FALSE'],
  ['kosong', 'NULL'], ['null', 'NULL'], ['nil', 'NULL'],
  ['dan', 'AND'], ['and', 'AND'],
  ['atau', 'OR'], ['or', 'OR'],
  ['bukan', 'NOT'], ['not', 'NOT'],
  ['jalankan', 'JALANKAN'],
  ['sebagai', 'AS'], ['as', 'AS'],
]);

class MohedeError extends Error {
  constructor(message, line = 1, col = 1) {
    super(message);
    this.name = 'MohedeError';
    this.line = line;
    this.col = col;
  }
}

class ReturnSignal {
  constructor(value) { this.value = value; }
}
class BreakSignal {}
class ContinueSignal {}

function formatError(err, source) {
  const line = err instanceof MohedeError ? err.line : 1;
  const col = err instanceof MohedeError ? err.col : 1;
  const lines = String(source).split(/\r?\n/);
  const srcLine = lines[Math.max(0, Math.min(lines.length - 1, line - 1))] ?? '';
  const pad = ' '.repeat(Math.max(0, col - 1));
  const snippet = `${line} | ${srcLine}\n${' '.repeat(String(line).length)} | ${pad}^`;
  return {
    message: err.message || String(err),
    line,
    col,
    snippet,
  };
}

// ============================================================
// 1. UTF-8 safe Base64URL Share Codec
// ============================================================

export function encodeShareCode(source) {
  const bytes = new TextEncoder().encode(String(source ?? ''));
  let bin = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

export function decodeShareCode(hashOrCode) {
  if (typeof hashOrCode !== 'string' || !hashOrCode.trim()) return null;
  let raw = hashOrCode.trim();
  if (raw.startsWith('#')) {
    const match = raw.match(/(?:^#|&)kode=([^&]+)/);
    if (!match) return null;
    raw = match[1];
  } else if (raw.startsWith('kode=')) {
    raw = raw.slice(5);
  }
  raw = raw.trim();
  if (!raw || !/^[A-Za-z0-9\-_]+$/.test(raw) || raw.length % 4 === 1) return null;
  try {
    let b64 = raw.replace(/-/g, '+').replace(/_/g, '/');
    while (b64.length % 4 !== 0) b64 += '=';
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  } catch {
    return null;
  }
}

// ============================================================
// 2. Lexer
// ============================================================

function tokenize(source) {
  const tokens = [];
  const n = source.length;
  let i = 0;
  let line = 1;
  let col = 1;

  const peek = (k = 0) => source[i + k] ?? '';
  const advance = () => {
    const ch = source[i++];
    if (ch === '\n') { line++; col = 1; } else { col++; }
    return ch;
  };

  while (i < n) {
    const ch = peek();
    if (ch === ' ' || ch === '\t' || ch === '\r') { advance(); continue; }
    if (ch === '\n') {
      const startL = line, startC = col;
      advance();
      tokens.push({ type: 'NEWLINE', value: '\n', line: startL, col: startC });
      continue;
    }
    if ((ch === '/' && peek(1) === '/') || ch === '#') {
      while (i < n && peek() !== '\n') advance();
      continue;
    }
    if (ch === '/' && peek(1) === '*') {
      advance(); advance();
      while (i < n && !(peek() === '*' && peek(1) === '/')) advance();
      if (i < n) { advance(); advance(); }
      continue;
    }

    const startLine = line, startCol = col;

    // Strings (with ${...} interpolation support)
    if (ch === '"' || ch === "'") {
      const quote = advance();
      const parts = [];
      let buf = '';
      let hasExpr = false;
      while (i < n && peek() !== quote) {
        if (peek() === '\\') {
          advance();
          const esc = advance();
          const map = { n: '\n', t: '\t', r: '\r', '\\': '\\', '"': '"', "'": "'", '$': '$' };
          buf += map[esc] ?? esc;
        } else if (quote === '"' && peek() === '$' && peek(1) === '{') {
          if (buf.length) { parts.push({ kind: 'text', value: buf }); buf = ''; }
          advance(); advance(); // consume ${
          const exprLine = line, exprCol = col;
          let depth = 1;
          let exprSrc = '';
          while (i < n && depth > 0) {
            const ec = peek();
            if (ec === '"' || ec === "'") {
              const q2 = advance();
              exprSrc += q2;
              while (i < n && peek() !== q2) {
                if (peek() === '\\') exprSrc += advance();
                if (i < n) exprSrc += advance();
              }
              if (i < n) exprSrc += advance();
            } else if (ec === '{') { depth++; exprSrc += advance(); }
            else if (ec === '}') {
              depth--;
              if (depth === 0) { advance(); break; }
              exprSrc += advance();
            } else {
              exprSrc += advance();
            }
          }
          if (depth !== 0) throw new MohedeError('Interpolasi "${...}" tidak ditutup dengan "}"', exprLine, exprCol);
          parts.push({ kind: 'expr', code: exprSrc, line: exprLine, col: exprCol });
          hasExpr = true;
        } else if (peek() === '\n') {
          throw new MohedeError('Teks literal tidak ditutup sebelum akhir baris', startLine, startCol);
        } else {
          buf += advance();
        }
      }
      if (i >= n) throw new MohedeError('Teks literal tidak ditutup', startLine, startCol);
      advance(); // closing quote
      if (buf.length || !parts.length) parts.push({ kind: 'text', value: buf });
      if (hasExpr) {
        tokens.push({ type: 'TEMPLATE', value: parts, line: startLine, col: startCol });
      } else {
        tokens.push({ type: 'STRING', value: parts[0].value, line: startLine, col: startCol });
      }
      continue;
    }

    // Numbers
    if (/[0-9]/.test(ch)) {
      let raw = '';
      if (ch === '0' && /[xXbBoO]/.test(peek(1))) {
        raw += advance() + advance();
        while (i < n && /[0-9a-fA-F_]/.test(peek())) raw += advance();
        while (i < n && /[a-zA-Z0-9_]/.test(peek())) advance(); // optional type suffix
        const clean = raw.slice(2).replace(/_/g, '');
        const base = raw[1].toLowerCase() === 'x' ? 16 : raw[1].toLowerCase() === 'b' ? 2 : 8;
        const val = parseInt(clean, base);
        if (Number.isNaN(val)) throw new MohedeError(`Literal angka tidak valid: ${raw}`, startLine, startCol);
        tokens.push({ type: 'NUMBER', value: val, line: startLine, col: startCol });
      } else {
        while (i < n && /[0-9_]/.test(peek())) raw += advance();
        if (peek() === '.' && /[0-9]/.test(peek(1))) {
          raw += advance();
          while (i < n && /[0-9_]/.test(peek())) raw += advance();
        }
        while (i < n && /[a-zA-Z]/.test(peek())) {
          // Consume numeric suffix like u32, f64, usize
          const rem = source.slice(i);
          const m = rem.match(/^(?:u8|u16|u32|u64|i8|i16|i32|i64|usize|isize|f32|f64)\b/);
          if (m) { for (let k = 0; k < m[0].length; k++) advance(); }
          break;
        }
        const val = Number(raw.replace(/_/g, ''));
        tokens.push({ type: 'NUMBER', value: val, line: startLine, col: startCol });
      }
      continue;
    }

    // Identifiers / Keywords
    if (/[A-Za-z_]/.test(ch)) {
      let ident = '';
      while (i < n && /[A-Za-z0-9_]/.test(peek())) ident += advance();
      const kw = KEYWORDS.get(ident);
      tokens.push({ type: kw ?? 'IDENT', value: ident, line: startLine, col: startCol });
      continue;
    }

    // Multi-char operators
    const three = source.slice(i, i + 3);
    const threeMap = { '...': 'SPREAD', '<<=': 'SHL_ASSIGN', '>>=': 'SHR_ASSIGN' };
    if (threeMap[three]) {
      advance(); advance(); advance();
      tokens.push({ type: threeMap[three], value: three, line: startLine, col: startCol });
      continue;
    }

    const two = source.slice(i, i + 2);
    const twoMap = {
      '??': 'COALESCE', '**': 'POWER', '==': 'EQ', '!=': 'NE', '<=': 'LE', '>=': 'GE',
      '+=': 'PLUS_ASSIGN', '-=': 'MINUS_ASSIGN', '*=': 'STAR_ASSIGN', '/=': 'SLASH_ASSIGN',
      '%=': 'PERCENT_ASSIGN', '&&': 'AND', '||': 'OR', '=>': 'ARROW', '..': 'DOTDOT',
      '<<': 'SHL', '>>': 'SHR', '+%': 'WRAP_PLUS', '-%': 'WRAP_MINUS', '*%': 'WRAP_STAR',
      '::': 'COLONCOLON', '->': 'THIN_ARROW',
    };
    if (twoMap[two]) {
      advance(); advance();
      tokens.push({ type: twoMap[two], value: two, line: startLine, col: startCol });
      continue;
    }

    const oneMap = {
      '+': 'PLUS', '-': 'MINUS', '*': 'STAR', '/': 'SLASH', '%': 'PERCENT',
      '(': 'LPAREN', ')': 'RPAREN', '{': 'LBRACE', '}': 'RBRACE',
      '[': 'LBRACK', ']': 'RBRACK', ',': 'COMMA', ';': 'SEMI', ':': 'COLON',
      '.': 'DOT', '=': 'ASSIGN', '<': 'LT', '>': 'GT', '!': 'NOT',
      '?': 'QUESTION', '|': 'PIPE', '&': 'AMP', '^': 'CARET', '~': 'TILDE', '@': 'AT',
    };
    if (oneMap[ch]) {
      advance();
      tokens.push({ type: oneMap[ch], value: ch, line: startLine, col: startCol });
      continue;
    }

    throw new MohedeError(`Karakter tidak dikenal: '${ch}'`, startLine, startCol);
  }

  tokens.push({ type: 'EOF', value: '', line, col });
  return collapseNaturalPhrases(tokens);
}

function collapseNaturalPhrases(tokens) {
  const out = [];
  const words = (idx, count) => {
    const arr = [];
    for (let k = 0; k < count; k++) {
      const t = tokens[idx + k];
      if (!t || t.type === 'NEWLINE' || t.type === 'EOF') return null;
      arr.push(String(t.value).toLowerCase());
    }
    return arr.join(' ');
  };

  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i];
    const w5 = words(i, 5);
    if (w5 === 'lebih besar atau sama dengan') {
      out.push({ type: 'GE', value: '>=', line: t.line, col: t.col }); i += 4; continue;
    }
    if (w5 === 'lebih kecil atau sama dengan') {
      out.push({ type: 'LE', value: '<=', line: t.line, col: t.col }); i += 4; continue;
    }
    const w3 = words(i, 3);
    if (w3 === 'lebih besar dari') {
      out.push({ type: 'GT', value: '>', line: t.line, col: t.col }); i += 2; continue;
    }
    if (w3 === 'lebih kecil dari') {
      out.push({ type: 'LT', value: '<', line: t.line, col: t.col }); i += 2; continue;
    }
    if (w3 === 'tidak sama dengan') {
      out.push({ type: 'NE', value: '!=', line: t.line, col: t.col }); i += 2; continue;
    }
    const w2 = words(i, 2);
    if (w2 === 'sama dengan') {
      out.push({ type: 'EQ', value: '==', line: t.line, col: t.col }); i += 1; continue;
    }
    out.push(t);
  }
  return out;
}

// ============================================================
// 3. Recursive-Descent Parser
// ============================================================

function parseProgram(tokens) {
  let pos = 0;
  const peek = (k = 0) => tokens[pos + k] ?? tokens[tokens.length - 1];
  const at = (...types) => types.includes(peek().type);
  const atWord = (...words) => peek().type === 'IDENT' && words.includes(peek().value);
  const peekWord = (k, ...words) => peek(k).type === 'IDENT' && words.includes(peek(k).value);
  const advance = () => tokens[pos++];
  const expect = (type, msg) => {
    if (peek().type !== type) {
      const t = peek();
      throw new MohedeError(msg || `Diharapkan ${type}, ditemukan '${t.value || t.type}'`, t.line, t.col);
    }
    return advance();
  };
  const expectWord = (word, msg) => {
    if (!atWord(word)) {
      const t = peek();
      throw new MohedeError(msg || `Diharapkan "${word}", ditemukan '${t.value || t.type}'`, t.line, t.col);
    }
    return advance();
  };
  const skipNewlines = () => {
    while (at('NEWLINE', 'SEMI')) advance();
  };
  const atStmtEnd = () => at('NEWLINE', 'SEMI', 'RBRACE', 'EOF') || atWord('selesai');

  function skipOptionalTypeAnnotation() {
    if (!at('COLON')) return;
    advance();
    let angle = 0;
    while (!at('EOF', 'NEWLINE', 'ASSIGN', 'COMMA', 'RPAREN', 'LBRACE', 'ARROW') && !atWord('maka')) {
      if (at('LT')) angle++;
      else if (at('GT') && angle > 0) angle--;
      else if (angle === 0 && at('SEMI')) break;
      advance();
    }
  }

  function parseBlock(stopTokens = []) {
    if (at('LBRACE')) {
      advance();
      const body = [];
      skipNewlines();
      while (!at('RBRACE', 'EOF')) {
        body.push(parseStatement());
        skipNewlines();
      }
      expect('RBRACE', 'Diharapkan "}" penutup blok');
      return body;
    }
    // Gaya Kertas block ending in `selesai` or one of stopTokens
    skipNewlines();
    const body = [];
    while (!at('EOF', ...stopTokens) && !atWord('selesai')) {
      body.push(parseStatement());
      skipNewlines();
    }
    return body;
  }

  function parseStatement() {
    skipNewlines();
    const t = peek();

    if (at('LET', 'CONST') || (atWord('simpan') && peek(1).type === 'IDENT')) return parseVarDecl();
    if (atWord('tulis', 'cetak', 'ucapkan', 'bilang') && !['ASSIGN', 'PLUS_ASSIGN', 'MINUS_ASSIGN', 'STAR_ASSIGN', 'SLASH_ASSIGN', 'PERCENT_ASSIGN'].includes(peek(1).type)) {
      return parsePrintStmt();
    }
    if (at('IF')) return parseIfStmt();
    if (at('WHILE')) return parseWhileStmt();
    if (at('REPEAT')) return parseRepeatStmt();
    if (atWord('hitung') && (peek(1).type === 'IN' || (peek(1).type === 'IDENT' && peek(2).type === 'IN'))) return parseHitungStmt();
    if (at('FOR')) return parseForStmt();
    if (at('FN')) {
      // Anonymous `tugas(...) => ...` used as expression vs named declaration
      if (peek(1).type === 'IDENT') return parseFnDecl();
    }
    if (at('JALANKAN')) return parseJalankanStmt();
    if (at('RETURN')) {
      advance();
      if (atStmtEnd()) {
        return { kind: 'Return', value: null, line: t.line, col: t.col };
      }
      return { kind: 'Return', value: parseExpression(), line: t.line, col: t.col };
    }
    if (at('BREAK')) { advance(); return { kind: 'Break', line: t.line, col: t.col }; }
    if (at('CONTINUE')) { advance(); return { kind: 'Continue', line: t.line, col: t.col }; }
    if (at('TRY')) return parseTryStmt();
    if (atWord('ubah') && peek(1).type === 'IDENT' && peekWord(2, 'jadi')) return parseUbahStmt();
    if (atWord('tambah', 'kurangi') && peek(1).type === 'IDENT' && peekWord(2, 'dengan')) return parseNaturalDeltaStmt();

    // Gaya Kertas `nama adalah expr` / `umur itu expr` / `x jadi expr`
    if (at('IDENT') && peekWord(1, 'adalah', 'itu')) {
      const nameTok = advance();
      advance(); // adalah / itu
      const value = parseExpression();
      return { kind: 'VarDecl', name: nameTok.value, isConst: false, value, line: nameTok.line, col: nameTok.col };
    }
    if (at('IDENT') && peekWord(1, 'jadi')) {
      const nameTok = advance();
      advance(); // jadi
      const value = parseExpression();
      return { kind: 'Assign', target: { kind: 'Ident', name: nameTok.value, line: nameTok.line, col: nameTok.col }, op: '=', value, line: nameTok.line, col: nameTok.col };
    }

    const expr = parseExpression();
    if (at('ASSIGN', 'PLUS_ASSIGN', 'MINUS_ASSIGN', 'STAR_ASSIGN', 'SLASH_ASSIGN', 'PERCENT_ASSIGN')) {
      const opTok = advance();
      const value = parseExpression();
      return { kind: 'Assign', target: expr, op: opTok.value, value, line: opTok.line, col: opTok.col };
    }
    return { kind: 'ExprStmt', expr, line: t.line, col: t.col };
  }

  function parseVarDecl() {
    const kw = advance();
    const nameTok = expect('IDENT', 'Diharapkan nama variabel');
    skipOptionalTypeAnnotation();
    let value = { kind: 'Literal', value: null, line: kw.line, col: kw.col };
    if (at('ASSIGN')) {
      advance();
      value = parseExpression();
    }
    return { kind: 'VarDecl', name: nameTok.value, isConst: kw.type === 'CONST', value, line: kw.line, col: kw.col };
  }

  function parseUbahStmt() {
    const kw = advance();
    const nameTok = expect('IDENT', 'Diharapkan nama variabel setelah "ubah"');
    expectWord('jadi', 'Diharapkan kata "jadi" setelah nama variabel');
    const value = parseExpression();
    return { kind: 'Assign', target: { kind: 'Ident', name: nameTok.value, line: nameTok.line, col: nameTok.col }, op: '=', value, line: kw.line, col: kw.col };
  }

  function parseNaturalDeltaStmt() {
    const kw = advance();
    const nameTok = expect('IDENT', `Diharapkan nama variabel setelah "${kw.value}"`);
    expectWord('dengan', `Diharapkan kata "dengan" setelah "${nameTok.value}"`);
    const value = parseExpression();
    const op = kw.value === 'tambah' ? '+=' : '-=';
    return { kind: 'Assign', target: { kind: 'Ident', name: nameTok.value, line: nameTok.line, col: nameTok.col }, op, value, line: kw.line, col: kw.col };
  }

  function parsePrintStmt() {
    const kw = advance();
    const args = [];
    // Detect call style `cetak(a, b)` where matching `)` is end of statement
    if (at('LPAREN')) {
      let depth = 0;
      let j = pos;
      let closeIdx = -1;
      while (j < tokens.length) {
        if (tokens[j].type === 'LPAREN') depth++;
        else if (tokens[j].type === 'RPAREN') {
          depth--;
          if (depth === 0) { closeIdx = j; break; }
        }
        j++;
      }
      const afterTok = closeIdx >= 0 ? tokens[closeIdx + 1] : null;
      const afterIsEnd = afterTok && (['NEWLINE', 'SEMI', 'RBRACE', 'EOF'].includes(afterTok.type) || (afterTok.type === 'IDENT' && afterTok.value === 'selesai'));
      if (closeIdx >= 0 && afterIsEnd) {
        advance(); // (
        if (!at('RPAREN')) {
          args.push(parseExpression());
          while (at('COMMA')) { advance(); args.push(parseExpression()); }
        }
        expect('RPAREN', 'Diharapkan ")"');
        return { kind: 'Print', args, line: kw.line, col: kw.col };
      }
    }
    if (!atStmtEnd()) {
      args.push(parseExpression());
      while (at('COMMA')) {
        advance();
        args.push(parseExpression());
      }
    }
    return { kind: 'Print', args, line: kw.line, col: kw.col };
  }

  function parseIfStmt() {
    const kw = advance();
    const cond = parseExpression();

    // Curly-brace style
    if (at('LBRACE')) {
      const thenBody = parseBlock();
      let elseBody = null;
      skipNewlines();
      if (at('ELSE')) {
        advance();
        if (at('IF')) elseBody = [parseIfStmt()];
        else elseBody = parseBlock();
      }
      return { kind: 'If', cond, thenBody, elseBody, line: kw.line, col: kw.col };
    }

    // Gaya Kertas style (`maka` optional or required)
    if (atWord('maka')) advance();
    // 1-line inline form: `jika x != 5 maka tulis "ok"`
    if (!at('NEWLINE', 'EOF')) {
      const single = parseStatement();
      return { kind: 'If', cond, thenBody: [single], elseBody: null, line: kw.line, col: kw.col };
    }
    const thenBody = parseBlock(['ELSE']);
    const branches = [{ cond, body: thenBody }];
    let elseBody = null;
    while (at('ELSE')) {
      advance();
      if (at('IF')) {
        advance();
        const c2 = parseExpression();
        if (atWord('maka')) advance();
        const b2 = parseBlock(['ELSE']);
        branches.push({ cond: c2, body: b2 });
      } else {
        if (atWord('maka')) advance();
        elseBody = parseBlock();
        break;
      }
    }
    expectWord('selesai', 'Diharapkan "selesai" untuk menutup blok "jika"');
    let node = elseBody;
    for (let k = branches.length - 1; k >= 0; k--) {
      node = { kind: 'If', cond: branches[k].cond, thenBody: branches[k].body, elseBody: node, line: kw.line, col: kw.col };
    }
    return node;
  }

  function parseWhileStmt() {
    const kw = advance();
    const cond = parseExpression();
    if (at('LBRACE')) {
      return { kind: 'While', cond, body: parseBlock(), line: kw.line, col: kw.col };
    }
    if (atWord('maka')) advance();
    const body = parseBlock();
    expectWord('selesai', 'Diharapkan "selesai" untuk menutup "selama"');
    return { kind: 'While', cond, body, line: kw.line, col: kw.col };
  }

  function parseRepeatStmt() {
    const kw = advance();
    const count = parseExpression();
    expect('KALI', 'Diharapkan kata "kali" setelah jumlah pengulangan');
    if (at('LBRACE')) {
      return { kind: 'Repeat', count, body: parseBlock(), line: kw.line, col: kw.col };
    }
    const body = parseBlock();
    expectWord('selesai', 'Diharapkan "selesai" untuk menutup "ulangi"');
    return { kind: 'Repeat', count, body, line: kw.line, col: kw.col };
  }

  function parseHitungStmt() {
    const kw = advance();
    let varName = 'angka';
    if (at('IDENT') && peek(1).type === 'IN') {
      varName = advance().value;
    }
    expect('IN', 'Diharapkan kata "dari" pada perulangan "hitung"');
    const start = parseExpression();
    expectWord('sampai', 'Diharapkan kata "sampai" pada perulangan "hitung"');
    const end = parseExpression();
    let step = null;
    if (atWord('langkah')) {
      advance();
      step = parseExpression();
    }
    if (at('LBRACE')) {
      return { kind: 'Hitung', varName, start, end, step, body: parseBlock(), line: kw.line, col: kw.col };
    }
    const body = parseBlock();
    expectWord('selesai', 'Diharapkan "selesai" untuk menutup "hitung"');
    return { kind: 'Hitung', varName, start, end, step, body, line: kw.line, col: kw.col };
  }

  function parseForStmt() {
    const kw = advance();
    if (at('SETIAP')) advance();
    const varTok = expect('IDENT', 'Diharapkan nama variabel perulangan');
    expect('IN', 'Diharapkan "dari" atau "dalam" pada perulangan "untuk"');
    const iterable = parseExpression();
    if (at('LBRACE')) {
      return { kind: 'ForEach', varName: varTok.value, iterable, body: parseBlock(), line: kw.line, col: kw.col };
    }
    const body = parseBlock();
    expectWord('selesai', 'Diharapkan "selesai" untuk menutup "untuk"');
    return { kind: 'ForEach', varName: varTok.value, iterable, body, line: kw.line, col: kw.col };
  }

  function parseParamList() {
    const params = [];
    if (!at('RPAREN')) {
      do {
        const pTok = expect('IDENT', 'Diharapkan nama parameter');
        skipOptionalTypeAnnotation();
        let defaultVal = null;
        if (at('ASSIGN')) {
          advance();
          defaultVal = parseExpression();
        }
        params.push({ name: pTok.value, defaultVal });
      } while (at('COMMA') && advance());
    }
    expect('RPAREN', 'Diharapkan ")" penutup parameter');
    return params;
  }

  function parseFnDecl() {
    const kw = advance();
    const nameTok = expect('IDENT', 'Diharapkan nama tugas');
    let params = [];
    if (at('LPAREN')) {
      advance();
      params = parseParamList();
    }
    skipOptionalTypeAnnotation();
    if (at('ARROW')) {
      advance();
      const expr = parseExpression();
      return { kind: 'FnDecl', name: nameTok.value, params, body: [{ kind: 'Return', value: expr, line: expr.line, col: expr.col }], line: kw.line, col: kw.col };
    }
    if (at('LBRACE')) {
      return { kind: 'FnDecl', name: nameTok.value, params, body: parseBlock(), line: kw.line, col: kw.col };
    }
    const body = parseBlock();
    expectWord('selesai', `Diharapkan "selesai" untuk menutup tugas "${nameTok.value}"`);
    return { kind: 'FnDecl', name: nameTok.value, params, body, line: kw.line, col: kw.col };
  }

  function parseJalankanStmt() {
    const kw = advance();
    const target = parsePrimary();
    if (target.kind === 'Call') return { kind: 'ExprStmt', expr: target, line: kw.line, col: kw.col };
    return { kind: 'ExprStmt', expr: { kind: 'Call', callee: target, args: [], line: kw.line, col: kw.col }, line: kw.line, col: kw.col };
  }

  function parseTryStmt() {
    const kw = advance();
    if (at('LBRACE')) {
      const tryBody = parseBlock();
      skipNewlines();
      expect('CATCH', 'Diharapkan "tangkap" setelah blok "coba"');
      let errVar = null;
      if (at('IDENT')) errVar = advance().value;
      const catchBody = parseBlock();
      return { kind: 'Try', tryBody, errVar, catchBody, line: kw.line, col: kw.col };
    }
    const tryBody = parseBlock(['CATCH']);
    expect('CATCH', 'Diharapkan "tangkap" setelah blok "coba"');
    let errVar = null;
    if (at('IDENT')) errVar = advance().value;
    const catchBody = parseBlock();
    expectWord('selesai', 'Diharapkan "selesai" untuk menutup "coba ... tangkap"');
    return { kind: 'Try', tryBody, errVar, catchBody, line: kw.line, col: kw.col };
  }

  function parseMatchExpr() {
    const kw = advance();
    const subject = parseExpression();
    const curly = at('LBRACE');
    if (curly) advance();
    skipNewlines();
    const arms = [];
    let defaultArm = null;
    const isMatchEnd = () => (curly ? at('RBRACE', 'EOF') : (at('EOF') || atWord('selesai')));
    while (!isMatchEnd()) {
      if (atWord('pola')) {
        advance();
        let pat;
        if (at('IDENT') && peek().value === '_') {
          advance();
          pat = { kind: 'Wildcard' };
        } else {
          const left = parseExpression();
          if (at('DOTDOT')) {
            advance();
            const right = parseExpression();
            pat = { kind: 'Range', start: left, end: right };
          } else {
            pat = { kind: 'Value', expr: left };
          }
        }
        if (at('ARROW') || atWord('maka')) advance();
        const body = at('LBRACE') ? { kind: 'Block', stmts: parseBlock() } : { kind: 'Expr', expr: parseExpression() };
        arms.push({ pat, body });
      } else if (atWord('lainnya') || at('ELSE')) {
        advance();
        if (at('ARROW') || atWord('maka')) advance();
        defaultArm = at('LBRACE') ? { kind: 'Block', stmts: parseBlock() } : { kind: 'Expr', expr: parseExpression() };
      } else {
        const u = peek();
        throw new MohedeError(`Diharapkan "pola" atau "lainnya" di dalam cocokkan, ditemukan '${u.value || u.type}'`, u.line, u.col);
      }
      if (at('COMMA')) advance();
      skipNewlines();
    }
    if (curly) expect('RBRACE', 'Diharapkan "}" penutup cocokkan');
    else expectWord('selesai', 'Diharapkan "selesai" penutup cocokkan');
    return { kind: 'Match', subject, arms, defaultArm, line: kw.line, col: kw.col };
  }

  // Expressions
  function parseExpression() { return parseCoalesce(); }

  function parseCoalesce() {
    let left = parseOr();
    while (at('COALESCE')) {
      const op = advance();
      left = { kind: 'Binary', op: '??', left, right: parseOr(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseOr() {
    let left = parseAnd();
    while (at('OR')) {
      const op = advance();
      left = { kind: 'Binary', op: '||', left, right: parseAnd(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseAnd() {
    let left = parseBitOr();
    while (at('AND')) {
      const op = advance();
      left = { kind: 'Binary', op: '&&', left, right: parseBitOr(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseBitOr() {
    let left = parseBitXor();
    while (at('PIPE')) {
      const op = advance();
      left = { kind: 'Binary', op: '|', left, right: parseBitXor(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseBitXor() {
    let left = parseBitAnd();
    while (at('CARET')) {
      const op = advance();
      left = { kind: 'Binary', op: '^', left, right: parseBitAnd(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseBitAnd() {
    let left = parseEquality();
    while (at('AMP')) {
      const op = advance();
      left = { kind: 'Binary', op: '&', left, right: parseEquality(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseEquality() {
    let left = parseComparison();
    while (at('EQ', 'NE')) {
      const op = advance();
      left = { kind: 'Binary', op: op.value, left, right: parseComparison(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseComparison() {
    let left = parseShift();
    while (at('LT', 'LE', 'GT', 'GE', 'IN')) {
      const op = advance();
      left = { kind: 'Binary', op: op.type === 'IN' ? 'in' : op.value, left, right: parseShift(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseShift() {
    let left = parseAdd();
    while (at('SHL', 'SHR')) {
      const op = advance();
      left = { kind: 'Binary', op: op.value, left, right: parseAdd(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseAdd() {
    let left = parseMul();
    while (at('PLUS', 'MINUS', 'WRAP_PLUS', 'WRAP_MINUS')) {
      const op = advance();
      left = { kind: 'Binary', op: op.value, left, right: parseMul(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseMul() {
    let left = parsePower();
    while (at('STAR', 'SLASH', 'PERCENT', 'WRAP_STAR')) {
      const op = advance();
      left = { kind: 'Binary', op: op.value, left, right: parsePower(), line: op.line, col: op.col };
    }
    return left;
  }

  function parsePower() {
    const left = parseUnary();
    if (at('POWER')) {
      const op = advance();
      return { kind: 'Binary', op: '**', left, right: parsePower(), line: op.line, col: op.col };
    }
    return left;
  }

  function parseUnary() {
    if (at('MINUS', 'PLUS', 'NOT', 'TILDE')) {
      const op = advance();
      const sym = op.type === 'NOT' ? '!' : op.value;
      return { kind: 'Unary', op: sym, arg: parseUnary(), line: op.line, col: op.col };
    }
    return parsePostfix();
  }

  function parsePostfix() {
    let expr = parsePrimary();
    while (true) {
      if (at('LPAREN')) {
        const lp = advance();
        const args = [];
        if (!at('RPAREN')) {
          args.push(parseExpression());
          while (at('COMMA')) { advance(); args.push(parseExpression()); }
        }
        expect('RPAREN', 'Diharapkan ")" penutup argumen');
        expr = { kind: 'Call', callee: expr, args, line: lp.line, col: lp.col };
      } else if (at('LBRACK')) {
        const lb = advance();
        const index = parseExpression();
        expect('RBRACK', 'Diharapkan "]" penutup indeks');
        expr = { kind: 'Index', object: expr, index, line: lb.line, col: lb.col };
      } else if (at('DOT')) {
        const dot = advance();
        const prop = expect('IDENT', 'Diharapkan nama properti setelah "."');
        expr = { kind: 'Member', object: expr, prop: prop.value, line: dot.line, col: dot.col };
      } else {
        break;
      }
    }
    return expr;
  }

  function isArrowLambdaAhead() {
    if (!at('LPAREN')) return false;
    let j = pos + 1;
    let depth = 1;
    while (j < tokens.length && depth > 0) {
      if (tokens[j].type === 'LPAREN') depth++;
      else if (tokens[j].type === 'RPAREN') depth--;
      j++;
    }
    return depth === 0 && tokens[j]?.type === 'ARROW';
  }

  function parsePrimary() {
    const t = peek();
    if (at('NUMBER', 'STRING')) { advance(); return { kind: 'Literal', value: t.value, line: t.line, col: t.col }; }
    if (at('TRUE')) { advance(); return { kind: 'Literal', value: true, line: t.line, col: t.col }; }
    if (at('FALSE')) { advance(); return { kind: 'Literal', value: false, line: t.line, col: t.col }; }
    if (at('NULL')) { advance(); return { kind: 'Literal', value: null, line: t.line, col: t.col }; }
    if (at('TEMPLATE')) { advance(); return { kind: 'Template', parts: t.value, line: t.line, col: t.col }; }
    if (at('MATCH')) return parseMatchExpr();

    // Anonymous function expression: `tugas(a, b) => a + b` or `tugas(a, b) { ... }`
    if (at('FN')) {
      advance();
      expect('LPAREN', 'Diharapkan "(" pada fungsi anonim');
      const params = parseParamList();
      skipOptionalTypeAnnotation();
      if (at('ARROW')) {
        advance();
        const bodyExpr = parseExpression();
        return { kind: 'Lambda', params, body: [{ kind: 'Return', value: bodyExpr, line: bodyExpr.line, col: bodyExpr.col }], line: t.line, col: t.col };
      }
      return { kind: 'Lambda', params, body: parseBlock(), line: t.line, col: t.col };
    }

    // Arrow lambda `(x, y) => expr` or parenthesized `(expr)`
    if (at('LPAREN')) {
      if (isArrowLambdaAhead()) {
        advance();
        const params = parseParamList();
        expect('ARROW', 'Diharapkan "=>"');
        if (at('LBRACE')) return { kind: 'Lambda', params, body: parseBlock(), line: t.line, col: t.col };
        const bodyExpr = parseExpression();
        return { kind: 'Lambda', params, body: [{ kind: 'Return', value: bodyExpr, line: bodyExpr.line, col: bodyExpr.col }], line: t.line, col: t.col };
      }
      advance();
      const expr = parseExpression();
      expect('RPAREN', 'Diharapkan ")"');
      return expr;
    }

    // List literal `[...]`
    if (at('LBRACK')) {
      advance();
      const items = [];
      skipNewlines();
      while (!at('RBRACK', 'EOF')) {
        items.push(parseExpression());
        skipNewlines();
        if (at('COMMA')) { advance(); skipNewlines(); } else break;
      }
      expect('RBRACK', 'Diharapkan "]" penutup daftar');
      return { kind: 'List', items, line: t.line, col: t.col };
    }

    // Object/Map literal `{ k: v, ... }`
    if (at('LBRACE')) {
      advance();
      const entries = [];
      skipNewlines();
      while (!at('RBRACE', 'EOF')) {
        const keyTok = peek();
        if (!at('IDENT', 'STRING')) throw new MohedeError('Diharapkan kunci peta (ident atau teks)', keyTok.line, keyTok.col);
        advance();
        expect('COLON', 'Diharapkan ":" setelah kunci peta');
        const val = parseExpression();
        entries.push({ key: keyTok.value, val });
        skipNewlines();
        if (at('COMMA')) { advance(); skipNewlines(); } else break;
      }
      expect('RBRACE', 'Diharapkan "}" penutup peta');
      return { kind: 'Map', entries, line: t.line, col: t.col };
    }

    if (at('IDENT')) {
      advance();
      return { kind: 'Ident', name: t.value, line: t.line, col: t.col };
    }

    throw new MohedeError(`Token tak terduga: '${t.value || t.type}'`, t.line, t.col);
  }

  const stmts = [];
  skipNewlines();
  while (!at('EOF')) {
    stmts.push(parseStatement());
    skipNewlines();
  }
  return stmts;
}

// ============================================================
// 4. Tree-Walk Evaluator
// ============================================================

class Env {
  constructor(parent = null) {
    this.parent = parent;
    this.values = new Map();
    this.consts = new Set();
  }
  define(name, value, isConst = false) {
    this.values.set(name, value);
    if (isConst) this.consts.add(name);
    else this.consts.delete(name);
  }
  get(name, line, col) {
    if (this.values.has(name)) return this.values.get(name);
    if (this.parent) return this.parent.get(name, line, col);
    throw new MohedeError(`Variabel atau tugas '${name}' belum didefinisikan`, line, col);
  }
  assign(name, value, line, col) {
    if (this.values.has(name)) {
      if (this.consts.has(name)) throw new MohedeError(`Tidak bisa mengubah konstanta tetap '${name}'`, line, col);
      this.values.set(name, value);
      return value;
    }
    if (this.parent) return this.parent.assign(name, value, line, col);
    throw new MohedeError(`Variabel '${name}' belum dideklarasikan`, line, col);
  }
}

function isTruthy(val) {
  return !(val === false || val === null || val === undefined || val === 0 || val === '');
}

function formatValue(val) {
  if (val === null || val === undefined) return 'kosong';
  if (val === true) return 'benar';
  if (val === false) return 'salah';
  if (typeof val === 'number') return Object.is(val, -0) ? '0' : String(val);
  if (typeof val === 'string') return val;
  if (Array.isArray(val)) return '[' + val.map(formatValue).join(', ') + ']';
  if (typeof val === 'object' && val.__fn) return `<tugas ${val.name || 'anonim'}>`;
  if (typeof val === 'object') {
    const pairs = Object.entries(val).map(([k, v]) => `${k}: ${formatValue(v)}`);
    return '{ ' + pairs.join(', ') + ' }';
  }
  return String(val);
}

function typeOfMohede(val) {
  if (val === null || val === undefined) return 'kosong';
  if (typeof val === 'boolean') return 'logika';
  if (typeof val === 'number') return 'angka';
  if (typeof val === 'string') return 'teks';
  if (Array.isArray(val)) return 'daftar';
  if (typeof val === 'object' && val.__fn) return 'tugas';
  if (typeof val === 'object') return 'peta';
  return typeof val;
}

function evalProgram(stmts, options) {
  const maxSteps = options.maxSteps ?? 50000;
  const maxCallDepth = options.maxCallDepth ?? 128;
  const output = [];
  let steps = 0;
  let callDepth = 0;

  function tick(node) {
    steps++;
    if (steps > maxSteps) {
      throw new MohedeError(
        `Batas langkah eksekusi (${maxSteps.toLocaleString('id-ID')}) terlampaui — periksa perulangan tak berujung`,
        node?.line ?? 1,
        node?.col ?? 1,
      );
    }
  }

  const globalEnv = new Env();
  const builtins = {
    panjang: (x, line, col) => {
      if (typeof x === 'string' || Array.isArray(x)) return x.length;
      if (x && typeof x === 'object') return Object.keys(x).length;
      throw new MohedeError('panjang() membutuhkan teks, daftar, atau peta', line, col);
    },
    tipe: (x) => typeOfMohede(x),
    teks: (x) => formatValue(x),
    bulat: (x) => Math.trunc(Number(x) || 0),
    pecahan: (x) => Number(x) || 0,
    mutlak: (x) => Math.abs(Number(x) || 0),
    rentang: (a, b) => {
      const start = b === undefined ? 0 : Number(a);
      const end = b === undefined ? Number(a) : Number(b);
      const arr = [];
      for (let v = start; v < end; v++) arr.push(v);
      return arr;
    },
    cetak: (...args) => { output.push(args.map(formatValue).join(' ')); return null; },
    tulis: (...args) => { output.push(args.map(formatValue).join(' ')); return null; },
  };
  for (const [k, fn] of Object.entries(builtins)) {
    globalEnv.define(k, { __fn: true, builtin: true, name: k, impl: fn }, true);
  }

  function execBlock(body, parentEnv) {
    const scope = new Env(parentEnv);
    for (const s of body) {
      execStmt(s, scope);
    }
  }

  function applyCompound(cur, op, val, line, col) {
    if (op === '=') return val;
    if (op === '+=') return (typeof cur === 'string' || typeof val === 'string') ? formatValue(cur) + formatValue(val) : cur + val;
    if (op === '-=') return cur - val;
    if (op === '*=') return cur * val;
    if (op === '/=') {
      if (val === 0) throw new MohedeError('Pembagian dengan nol tidak diizinkan', line, col);
      return cur / val;
    }
    if (op === '%=') {
      if (val === 0) throw new MohedeError('Modulo dengan nol tidak diizinkan', line, col);
      return cur % val;
    }
    throw new MohedeError(`Operator penugasan tidak dikenal: ${op}`, line, col);
  }

  function execStmt(stmt, env) {
    tick(stmt);
    switch (stmt.kind) {
      case 'VarDecl': {
        const val = evalExpr(stmt.value, env);
        env.define(stmt.name, val, stmt.isConst);
        return;
      }
      case 'Assign': {
        const rhs = evalExpr(stmt.value, env);
        if (stmt.target.kind === 'Ident') {
          const next = stmt.op === '=' ? rhs : applyCompound(env.get(stmt.target.name, stmt.line, stmt.col), stmt.op, rhs, stmt.line, stmt.col);
          env.assign(stmt.target.name, next, stmt.line, stmt.col);
          return;
        }
        if (stmt.target.kind === 'Member') {
          const obj = evalExpr(stmt.target.object, env);
          if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
            throw new MohedeError(`Tidak bisa mengisi properti '${stmt.target.prop}' pada nilai bukan peta`, stmt.line, stmt.col);
          }
          obj[stmt.target.prop] = stmt.op === '=' ? rhs : applyCompound(obj[stmt.target.prop], stmt.op, rhs, stmt.line, stmt.col);
          return;
        }
        if (stmt.target.kind === 'Index') {
          const obj = evalExpr(stmt.target.object, env);
          const idx = evalExpr(stmt.target.index, env);
          if (Array.isArray(obj)) {
            const realIdx = idx < 0 ? obj.length + idx : idx;
            obj[realIdx] = stmt.op === '=' ? rhs : applyCompound(obj[realIdx], stmt.op, rhs, stmt.line, stmt.col);
            return;
          }
          if (obj && typeof obj === 'object') {
            const key = String(idx);
            obj[key] = stmt.op === '=' ? rhs : applyCompound(obj[key], stmt.op, rhs, stmt.line, stmt.col);
            return;
          }
          throw new MohedeError('Target indeks tidak bisa diubah', stmt.line, stmt.col);
        }
        throw new MohedeError('Target penugasan tidak valid', stmt.line, stmt.col);
      }
      case 'Print': {
        const vals = stmt.args.map((a) => formatValue(evalExpr(a, env)));
        output.push(vals.join(' '));
        return;
      }
      case 'If': {
        if (isTruthy(evalExpr(stmt.cond, env))) {
          execBlock(stmt.thenBody, env);
        } else if (stmt.elseBody) {
          if (Array.isArray(stmt.elseBody)) execBlock(stmt.elseBody, env);
          else execStmt(stmt.elseBody, env);
        }
        return;
      }
      case 'While': {
        while (isTruthy(evalExpr(stmt.cond, env))) {
          tick(stmt);
          try { execBlock(stmt.body, env); }
          catch (sig) {
            if (sig instanceof BreakSignal) break;
            if (sig instanceof ContinueSignal) continue;
            throw sig;
          }
        }
        return;
      }
      case 'Repeat': {
        const count = Math.trunc(Number(evalExpr(stmt.count, env)));
        for (let k = 0; k < count; k++) {
          tick(stmt);
          try { execBlock(stmt.body, env); }
          catch (sig) {
            if (sig instanceof BreakSignal) break;
            if (sig instanceof ContinueSignal) continue;
            throw sig;
          }
        }
        return;
      }
      case 'Hitung': {
        const start = Number(evalExpr(stmt.start, env));
        const end = Number(evalExpr(stmt.end, env));
        let step = stmt.step ? Number(evalExpr(stmt.step, env)) : (start <= end ? 1 : -1);
        if (step === 0) throw new MohedeError('Langkah perulangan hitung tidak boleh 0', stmt.line, stmt.col);
        const ascending = step > 0;
        for (let v = start; ascending ? v <= end : v >= end; v += step) {
          tick(stmt);
          const loopEnv = new Env(env);
          loopEnv.define(stmt.varName, v, false);
          try {
            for (const s of stmt.body) execStmt(s, loopEnv);
          } catch (sig) {
            if (sig instanceof BreakSignal) break;
            if (sig instanceof ContinueSignal) continue;
            throw sig;
          }
        }
        return;
      }
      case 'ForEach': {
        const iter = evalExpr(stmt.iterable, env);
        const list = Array.isArray(iter) ? iter : typeof iter === 'string' ? [...iter] : null;
        if (!list) throw new MohedeError('Perulangan "untuk" membutuhkan daftar atau teks', stmt.line, stmt.col);
        for (const item of list) {
          tick(stmt);
          const loopEnv = new Env(env);
          loopEnv.define(stmt.varName, item, false);
          try {
            for (const s of stmt.body) execStmt(s, loopEnv);
          } catch (sig) {
            if (sig instanceof BreakSignal) break;
            if (sig instanceof ContinueSignal) continue;
            throw sig;
          }
        }
        return;
      }
      case 'FnDecl': {
        const fnObj = { __fn: true, builtin: false, name: stmt.name, params: stmt.params, body: stmt.body, closure: env };
        env.define(stmt.name, fnObj, false);
        return;
      }
      case 'Return': {
        const val = stmt.value ? evalExpr(stmt.value, env) : null;
        throw new ReturnSignal(val);
      }
      case 'Break': throw new BreakSignal();
      case 'Continue': throw new ContinueSignal();
      case 'Try': {
        try {
          execBlock(stmt.tryBody, env);
        } catch (err) {
          if (err instanceof ReturnSignal || err instanceof BreakSignal || err instanceof ContinueSignal) throw err;
          // Do not catch step/recursion safety guards so infinite loops cannot hide inside coba
          if (err instanceof MohedeError && /Batas (langkah|kedalaman rekursi)/.test(err.message)) throw err;
          const catchEnv = new Env(env);
          if (stmt.errVar) catchEnv.define(stmt.errVar, err.message || String(err), false);
          for (const s of stmt.catchBody) execStmt(s, catchEnv);
        }
        return;
      }
      case 'ExprStmt': {
        evalExpr(stmt.expr, env);
        return;
      }
      default:
        throw new MohedeError(`Pernyataan tidak dikenal: ${stmt.kind}`, stmt.line, stmt.col);
    }
  }

  function callFunction(fn, args, line, col) {
    if (!fn || !fn.__fn) throw new MohedeError('Target pemanggilan bukan tugas/fungsi', line, col);
    if (fn.builtin) {
      if (fn.name === 'panjang') return fn.impl(args[0], line, col);
      return fn.impl(...args);
    }
    if (callDepth >= maxCallDepth) {
      throw new MohedeError(`Batas kedalaman rekursi (${maxCallDepth}) terlampaui`, line, col);
    }
    callDepth++;
    try {
      const fnEnv = new Env(fn.closure);
      for (let k = 0; k < fn.params.length; k++) {
        const p = fn.params[k];
        const val = k < args.length ? args[k] : (p.defaultVal ? evalExpr(p.defaultVal, fnEnv) : null);
        fnEnv.define(p.name, val, false);
      }
      for (const s of fn.body) execStmt(s, fnEnv);
      return null;
    } catch (sig) {
      if (sig instanceof ReturnSignal) return sig.value;
      throw sig;
    } finally {
      callDepth--;
    }
  }

  function evalExpr(expr, env) {
    tick(expr);
    switch (expr.kind) {
      case 'Literal': return expr.value;
      case 'Ident': return env.get(expr.name, expr.line, expr.col);
      case 'Template': {
        let out = '';
        for (const p of expr.parts) {
          if (p.kind === 'text') out += p.value;
          else {
            const subTokens = tokenize(p.code);
            const subAst = parseProgram(subTokens);
            if (!subAst.length || subAst[0].kind !== 'ExprStmt') {
              throw new MohedeError('Ekspresi interpolasi "${...}" tidak valid', p.line, p.col);
            }
            out += formatValue(evalExpr(subAst[0].expr, env));
          }
        }
        return out;
      }
      case 'List': return expr.items.map((it) => evalExpr(it, env));
      case 'Map': {
        const obj = {};
        for (const e of expr.entries) obj[e.key] = evalExpr(e.val, env);
        return obj;
      }
      case 'Lambda':
        return { __fn: true, builtin: false, name: 'anonim', params: expr.params, body: expr.body, closure: env };
      case 'Unary': {
        const v = evalExpr(expr.arg, env);
        if (expr.op === '-') return -Number(v);
        if (expr.op === '+') return +Number(v);
        if (expr.op === '!') return !isTruthy(v);
        if (expr.op === '~') return ~Math.trunc(Number(v));
        throw new MohedeError(`Operator uner tidak dikenal: ${expr.op}`, expr.line, expr.col);
      }
      case 'Binary': {
        if (expr.op === '??') {
          const l = evalExpr(expr.left, env);
          return (l === null || l === undefined) ? evalExpr(expr.right, env) : l;
        }
        if (expr.op === '&&') {
          const l = evalExpr(expr.left, env);
          return isTruthy(l) ? evalExpr(expr.right, env) : l;
        }
        if (expr.op === '||') {
          const l = evalExpr(expr.left, env);
          return isTruthy(l) ? l : evalExpr(expr.right, env);
        }
        const l = evalExpr(expr.left, env);
        const r = evalExpr(expr.right, env);
        switch (expr.op) {
          case '+':
          case '+%':
            if (typeof l === 'string' || typeof r === 'string') return formatValue(l) + formatValue(r);
            return l + r;
          case '-':
          case '-%': return l - r;
          case '*':
          case '*%': return l * r;
          case '/':
            if (r === 0) throw new MohedeError('Pembagian dengan nol tidak diizinkan', expr.line, expr.col);
            return l / r;
          case '%':
            if (r === 0) throw new MohedeError('Modulo dengan nol tidak diizinkan', expr.line, expr.col);
            return l % r;
          case '**': return l ** r;
          case '==': return l === r;
          case '!=': return l !== r;
          case '<': return l < r;
          case '<=': return l <= r;
          case '>': return l > r;
          case '>=': return l >= r;
          case '&': return (l | 0) & (r | 0);
          case '|': return (l | 0) | (r | 0);
          case '^': return (l | 0) ^ (r | 0);
          case '<<': return (l | 0) << (r | 0);
          case '>>': return (l | 0) >> (r | 0);
          case 'in':
            if (Array.isArray(r)) return r.includes(l);
            if (typeof r === 'string') return r.includes(String(l));
            if (r && typeof r === 'object') return Object.prototype.hasOwnProperty.call(r, String(l));
            return false;
          default:
            throw new MohedeError(`Operator biner tidak dikenal: ${expr.op}`, expr.line, expr.col);
        }
      }
      case 'Index': {
        const obj = evalExpr(expr.object, env);
        const idx = evalExpr(expr.index, env);
        if (Array.isArray(obj) || typeof obj === 'string') {
          const realIdx = idx < 0 ? obj.length + idx : idx;
          if (realIdx < 0 || realIdx >= obj.length) {
            throw new MohedeError(`Indeks ${idx} di luar batas panjang ${obj.length}`, expr.line, expr.col);
          }
          return obj[realIdx];
        }
        if (obj && typeof obj === 'object') return obj[String(idx)] ?? null;
        throw new MohedeError('Nilai ini tidak mendukung pengindeksan [...]', expr.line, expr.col);
      }
      case 'Member': {
        const obj = evalExpr(expr.object, env);
        if (Array.isArray(obj)) {
          if (expr.prop === 'panjang') return obj.length;
          const arrMethods = {
            push: (...xs) => { obj.push(...xs); return obj.length; },
            tambah: (...xs) => { obj.push(...xs); return obj.length; },
            pop: () => (obj.length ? obj.pop() : null),
            gabung: (sep = '') => obj.map(formatValue).join(String(sep)),
            balik: () => [...obj].reverse(),
          };
          if (arrMethods[expr.prop]) return { __fn: true, builtin: true, name: expr.prop, impl: arrMethods[expr.prop] };
        }
        if (typeof obj === 'string') {
          if (expr.prop === 'panjang') return obj.length;
          const strMethods = {
            hurufBesar: () => obj.toUpperCase(),
            hurufKecil: () => obj.toLowerCase(),
            potong: () => obj.trim(),
            pisah: (sep = '') => obj.split(String(sep)),
            ganti: (a, b) => obj.replaceAll(String(a), String(b)),
          };
          if (strMethods[expr.prop]) return { __fn: true, builtin: true, name: expr.prop, impl: strMethods[expr.prop] };
        }
        if (obj && typeof obj === 'object') {
          return obj[expr.prop] ?? null;
        }
        throw new MohedeError(`Tidak bisa membaca properti '${expr.prop}'`, expr.line, expr.col);
      }
      case 'Call': {
        const fn = evalExpr(expr.callee, env);
        const args = expr.args.map((a) => evalExpr(a, env));
        return callFunction(fn, args, expr.line, expr.col);
      }
      case 'Match': {
        const subj = evalExpr(expr.subject, env);
        for (const arm of expr.arms) {
          let matched = false;
          if (arm.pat.kind === 'Wildcard') matched = true;
          else if (arm.pat.kind === 'Value') matched = subj === evalExpr(arm.pat.expr, env);
          else if (arm.pat.kind === 'Range') {
            const a = evalExpr(arm.pat.start, env);
            const b = evalExpr(arm.pat.end, env);
            matched = subj >= a && subj <= b;
          }
          if (matched) {
            if (arm.body.kind === 'Expr') return evalExpr(arm.body.expr, env);
            execBlock(arm.body.stmts, env);
            return null;
          }
        }
        if (expr.defaultArm) {
          if (expr.defaultArm.kind === 'Expr') return evalExpr(expr.defaultArm.expr, env);
          execBlock(expr.defaultArm.stmts, env);
        }
        return null;
      }
      default:
        throw new MohedeError(`Ekspresi tidak dikenal: ${expr.kind}`, expr.line, expr.col);
    }
  }

  for (const s of stmts) execStmt(s, globalEnv);
  return output;
}

// ============================================================
// 5. `profil inti` Static ABI Layout & Assertion Inspector
// ============================================================

function alignUp(offset, align) {
  if (align <= 1) return offset;
  return Math.ceil(offset / align) * align;
}

function resolveTypeLayout(typeStr, structMap) {
  const t = typeStr.trim();
  if (t.startsWith('*')) return { size: 8, align: 8 };
  if (t.startsWith('&')) return { size: 16, align: 8 };
  const arrMatch = t.match(/^\[(.+);\s*([0-9_]+)\s*\]$/);
  if (arrMatch) {
    const elem = resolveTypeLayout(arrMatch[1], structMap);
    const count = Number(arrMatch[2].replace(/_/g, ''));
    return { size: elem.size * count, align: elem.align };
  }
  if (SCALAR_ABI[t]) return SCALAR_ABI[t];
  if (structMap.has(t)) {
    const s = structMap.get(t);
    return { size: s.size, align: s.align };
  }
  return null;
}

function evalConstExpr(exprStr, structMap) {
  // Replace ukuran(T), sejajar(T), geser(Struct, field)
  let resolved = exprStr.trim();
  resolved = resolved.replace(/\bukuran\s*\(\s*([^)]+)\s*\)/g, (_, typeName) => {
    const info = resolveTypeLayout(typeName, structMap);
    if (!info) throw new Error(`Tipe tidak dikenal pada ukuran(${typeName.trim()})`);
    return String(info.size);
  });
  resolved = resolved.replace(/\bsejajar\s*\(\s*([^)]+)\s*\)/g, (_, typeName) => {
    const info = resolveTypeLayout(typeName, structMap);
    if (!info) throw new Error(`Tipe tidak dikenal pada sejajar(${typeName.trim()})`);
    return String(info.align);
  });
  resolved = resolved.replace(/\bgeser\s*\(\s*(\w+)\s*,\s*(\w+)\s*\)/g, (_, sName, fName) => {
    const st = structMap.get(sName);
    if (!st) throw new Error(`Struktur '${sName}' tidak dikenal pada geser()`);
    const fld = st.fields.find((f) => f.name === fName);
    if (!fld) throw new Error(`Bidang '${fName}' tidak ditemukan pada struktur '${sName}'`);
    return String(fld.offset);
  });

  // Safe parse & evaluate using our own Mohede lexer/parser/evaluator (no JS eval!)
  const toks = tokenize(resolved);
  const ast = parseProgram(toks);
  if (ast.length !== 1 || ast[0].kind !== 'ExprStmt') {
    throw new Error(`Ekspresi kompilasi tidak valid: ${exprStr}`);
  }
  const out = evalProgram([{ kind: 'Print', args: [ast[0].expr], line: 1, col: 1 }], { maxSteps: 2000, maxCallDepth: 16 });
  return out[0];
}

export function inspectIntiLayout(source) {
  const clean = String(source)
    .replace(/\/\/[^\n]*/g, '')
    .replace(/\/\*[\s\S]*?\*\//g, '');

  const structs = [];
  const structMap = new Map();
  const assertions = [];
  const errors = [];

  // Parse attribute-annotated `struktur Name { ... }` blocks
  const structRe = /((?:@\w+(?:\([^)]*\))?\s*)*)\bstruktur\s+(\w+)\s*\{([^}]*)\}/g;
  let match;
  while ((match = structRe.exec(clean)) !== null) {
    const attrBlock = match[1] || '';
    const name = match[2];
    const body = match[3];
    const packed = /@padat\b/.test(attrBlock);
    const alignMatch = attrBlock.match(/@sejajar\s*\(\s*(\d+)\s*\)/);
    const forcedAlign = alignMatch ? Number(alignMatch[1]) : 1;

    const fields = [];
    let offset = 0;
    let maxAlign = 1;
    let bfUnitOffset = -1;
    let bfUnitSize = 0;
    let bfBitCursor = 0;

    const flushBitfield = () => {
      if (bfUnitOffset >= 0) {
        offset = bfUnitOffset + bfUnitSize;
        bfUnitOffset = -1;
        bfUnitSize = 0;
        bfBitCursor = 0;
      }
    };

    const rawFields = body.split(/[,\n]/).map((s) => s.trim()).filter(Boolean);
    for (const line of rawFields) {
      const bfMatch = line.match(/^(\w+)\s*:\s*([^:]+?)\s*:\s*(\d+)$/);
      if (bfMatch) {
        const [, fName, fTypeRaw, bitsStr] = bfMatch;
        const fType = fTypeRaw.trim();
        const bits = Number(bitsStr);
        const info = resolveTypeLayout(fType, structMap);
        if (!info) { errors.push(`E010: Tipe tidak dikenal '${fType}' pada ${name}.${fName}`); continue; }
        const maxBits = info.size * 8;
        if (bits <= 0 || bits > maxBits) {
          errors.push(`E011: Lebar bitfield ${bits} pada ${name}.${fName} melebihi tipe ${fType} (${maxBits} bit)`);
          continue;
        }
        const fAlign = packed ? 1 : info.align;
        if (fAlign > maxAlign) maxAlign = fAlign;
        if (bfUnitOffset < 0 || bfUnitSize !== info.size || bfBitCursor + bits > maxBits) {
          flushBitfield();
          offset = alignUp(offset, fAlign);
          bfUnitOffset = offset;
          bfUnitSize = info.size;
          bfBitCursor = 0;
        }
        fields.push({ name: fName, type: `${fType}:${bits}`, offset: bfUnitOffset, size: info.size, bits, bitOffset: bfBitCursor });
        bfBitCursor += bits;
        continue;
      }

      const fMatch = line.match(/^(\w+)\s*:\s*(.+)$/);
      if (!fMatch) continue;
      flushBitfield();
      const [, fName, fTypeRaw] = fMatch;
      const fType = fTypeRaw.trim();
      const info = resolveTypeLayout(fType, structMap);
      if (!info) { errors.push(`E010: Tipe tidak dikenal '${fType}' pada ${name}.${fName}`); continue; }
      const fAlign = packed ? 1 : info.align;
      if (fAlign > maxAlign) maxAlign = fAlign;
      offset = alignUp(offset, fAlign);
      fields.push({ name: fName, type: fType, offset, size: info.size });
      offset += info.size;
    }

    flushBitfield();
    const finalAlign = Math.max(packed ? 1 : maxAlign, forcedAlign);
    const finalSize = alignUp(offset, finalAlign);
    const item = { name, size: finalSize, align: finalAlign, packed, fields };
    structs.push(item);
    structMap.set(name, item);
  }

  // Evaluate `pastikan_kompilasi(cond, "msg"?)` using balanced-paren scan
  const assertStartRe = /\bpastikan_kompilasi\s*\(/g;
  let am;
  while ((am = assertStartRe.exec(clean)) !== null) {
    const startIdx = am.index + am[0].length;
    let depth = 1;
    let endIdx = -1;
    let inStr = null;
    for (let k = startIdx; k < clean.length; k++) {
      const c = clean[k];
      if (inStr) { if (c === '\\') k++; else if (c === inStr) inStr = null; continue; }
      if (c === '"' || c === "'") { inStr = c; continue; }
      if (c === '(') depth++;
      else if (c === ')') {
        depth--;
        if (depth === 0) { endIdx = k; break; }
      }
    }
    if (endIdx < 0) { errors.push('E008: pastikan_kompilasi tidak ditutup dengan ")"'); continue; }
    const rawArgs = clean.slice(startIdx, endIdx).trim();
    // Split top-level comma separating condition and optional message
    let argDepth = 0;
    let splitIdx = -1;
    inStr = null;
    for (let k = 0; k < rawArgs.length; k++) {
      const c = rawArgs[k];
      if (inStr) { if (c === '\\') k++; else if (c === inStr) inStr = null; continue; }
      if (c === '"' || c === "'") { inStr = c; continue; }
      if (c === '(') argDepth++;
      else if (c === ')') argDepth--;
      else if (c === ',' && argDepth === 0) { splitIdx = k; break; }
    }
    const condExpr = splitIdx >= 0 ? rawArgs.slice(0, splitIdx).trim() : rawArgs;
    const msgRaw = splitIdx >= 0 ? rawArgs.slice(splitIdx + 1).trim() : '';
    const msg = msgRaw.replace(/^["']|["']$/g, '') || condExpr;
    try {
      const val = evalConstExpr(condExpr, structMap);
      const ok = val === 'benar' || val === 'true';
      assertions.push({ expr: condExpr, ok, message: msg });
      if (!ok) errors.push(`E008: pastikan_kompilasi gagal — ${msg} (${condExpr})`);
    } catch (e) {
      assertions.push({ expr: condExpr, ok: false, message: e.message });
      errors.push(`E008: ${e.message}`);
    }
  }

  return { structs, assertions, errors };
}

function isIntiProgram(source) {
  const stripped = String(source)
    .replace(/\/\/[^\n]*/g, '')
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/"(?:\\.|[^"\\])*"/g, '""');
  return /\bstruktur\s+\w+\s*\{/.test(stripped) || /\bpastikan_kompilasi\s*\(/.test(stripped);
}

// ============================================================
// 6. Main Entry Point
// ============================================================

export function runMohede(source, options = {}) {
  const t0 = typeof performance !== 'undefined' ? performance.now() : Date.now();
  const elapsed = () => Number(((typeof performance !== 'undefined' ? performance.now() : Date.now()) - t0).toFixed(2));

  try {
    if (isIntiProgram(source)) {
      const report = inspectIntiLayout(source);
      const lines = ['[profil inti — Inspeksi Tata Letak ABI x86-64]'];
      for (const s of report.structs) {
        const flags = [s.packed ? '@padat' : '@tataletak(c)', `@sejajar(${s.align})`].join(' ');
        lines.push(`struktur ${s.name}  =>  ukuran = ${s.size} B, sejajar = ${s.align} B  (${flags})`);
        for (const f of s.fields) {
          const bf = f.bits ? ` [bit ${f.bitOffset}..${f.bitOffset + f.bits - 1}]` : '';
          lines.push(`   +${String(f.offset).padStart(2, ' ')}  ${f.name}: ${f.type}${bf}`);
        }
      }
      if (report.assertions.length) {
        lines.push('');
        lines.push('[pastikan_kompilasi]');
        for (const a of report.assertions) {
          lines.push(`  ${a.ok ? '✓' : '✖'} ${a.expr}${a.message !== a.expr ? ` — ${a.message}` : ''}`);
        }
      }
      if (report.errors.length > 0) {
        return {
          ok: false,
          output: lines,
          error: { message: report.errors[0], line: 1, col: 1, snippet: '' },
          durationMs: elapsed(),
          mode: 'inti',
          layoutReport: report.structs,
        };
      }
      return {
        ok: true,
        output: lines,
        error: null,
        durationMs: elapsed(),
        mode: 'inti',
        layoutReport: report.structs,
      };
    }

    const tokens = tokenize(String(source ?? ''));
    const ast = parseProgram(tokens);
    const output = evalProgram(ast, options);
    return {
      ok: true,
      output,
      error: null,
      durationMs: elapsed(),
      mode: 'aplikasi',
      layoutReport: null,
    };
  } catch (err) {
    return {
      ok: false,
      output: [],
      error: formatError(err, source),
      durationMs: elapsed(),
      mode: 'aplikasi',
      layoutReport: null,
    };
  }
}
