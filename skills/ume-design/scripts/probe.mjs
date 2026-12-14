import { readFileSync, realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const K_TOML_SECTION = /^\s*\[([^\]]+)\]\s*(?:#.*)?$/;
const K_TOML_PENPOT_SECTION = /^(?:(?:mcp_servers|mcpServers|mcp)\.)?(?:"penpot"|'penpot'|penpot)$/;
const K_TOML_URL = /^\s*(?:url|http_url)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|'([^']*)')\s*(?:#.*)?$/;

function findPenpotUrl(node) {
  if (!node || typeof node !== 'object') return null;
  if (node.mcpServers?.penpot?.url) return node.mcpServers.penpot.url;
  if (node.mcp_servers?.penpot?.url) return node.mcp_servers.penpot.url;
  if (node.mcp?.penpot?.url) return node.mcp.penpot.url;
  if (node.penpot?.url) return node.penpot.url;
  for (const value of Object.values(node)) {
    const url = findPenpotUrl(value);
    if (url) return url;
  }
  return null;
}

function findPenpotUrlInToml(text) {
  let inPenpotSection = false;
  for (const line of text.split(/\r?\n/)) {
    const sectionMatch = line.match(K_TOML_SECTION);
    if (sectionMatch) {
      inPenpotSection = K_TOML_PENPOT_SECTION.test(sectionMatch[1].trim());
      continue;
    }
    if (!inPenpotSection) continue;
    const urlMatch = line.match(K_TOML_URL);
    if (!urlMatch) continue;
    if (urlMatch[2] !== undefined) return urlMatch[2];
    return urlMatch[1].replace(/\\(["\\])/g, '$1');
  }
  return null;
}

function readPenpotUrlFromConfig(configPath) {
  try {
    const raw = readFileSync(configPath, 'utf8');
    const url = configPath.endsWith('.toml')
      ? findPenpotUrlInToml(raw)
      : findPenpotUrl(JSON.parse(raw));
    if (!url) return { error: `no penpot MCP server in ${configPath}` };
    return { url };
  } catch (error) {
    return { error: `cannot read ${configPath}: ${error.message}` };
  }
}

export function defaultConfigPaths(env = process.env) {
  const home = env.HOME ?? '';
  const xdgConfig = env.XDG_CONFIG_HOME || `${home}/.config`;
  return [
    `${home}/.claude.json`,
    `${home}/.codex/config.toml`,
    `${home}/.gemini/config/mcp_config.json`,
    `${xdgConfig}/opencode/opencode.json`,
    `${home}/.cursor/mcp.json`,
  ];
}

export function resolvePenpotUrl(env = process.env) {
  if (env.PENPOT_MCP_URL) return { url: env.PENPOT_MCP_URL };
  if (env.PENPOT_MCP_CONFIG) return readPenpotUrlFromConfig(env.PENPOT_MCP_CONFIG);
  const errors = [];
  for (const configPath of defaultConfigPaths(env)) {
    const result = readPenpotUrlFromConfig(configPath);
    if (result.url) return result;
    errors.push(result.error);
  }
  return { error: errors.join('; ') };
}

async function rpc(url, sessionId, body) {
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      accept: 'application/json, text/event-stream',
      ...(sessionId ? { 'mcp-session-id': sessionId } : {}),
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(20000),
  });
  const text = (await response.text()).trimStart();
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${text.slice(0, 160)}`);
  }
  const json = text.startsWith('{')
    ? text
    : text
        .split('\n')
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trim())
        .filter(Boolean)
        .pop();
  return {
    sessionId: response.headers.get('mcp-session-id') ?? sessionId,
    message: json ? JSON.parse(json) : null,
  };
}

export async function probePenpot() {
  const resolved = resolvePenpotUrl();
  if (resolved.error) return { ok: false, configError: true, reason: resolved.error };
  try {
    const init = await rpc(resolved.url, null, {
      jsonrpc: '2.0',
      id: 1,
      method: 'initialize',
      params: {
        protocolVersion: '2025-06-18',
        capabilities: {},
        clientInfo: { name: 'penpot-probe', version: '1' },
      },
    });
    await rpc(resolved.url, init.sessionId, { jsonrpc: '2.0', method: 'notifications/initialized' });
    const call = await rpc(resolved.url, init.sessionId, {
      jsonrpc: '2.0',
      id: 2,
      method: 'tools/call',
      params: { name: 'execute_code', arguments: { code: 'return penpot.currentFile?.name ?? null;' } },
    });
    const text = (
      call.message?.result?.content?.map((part) => part.text).join(' ') ??
      JSON.stringify(call.message?.error) ??
      ''
    ).trim();
    const ok =
      Boolean(call.message?.result) &&
      !call.message.result.isError &&
      Boolean(text) &&
      text !== 'null' &&
      !text.includes('Tool execution failed');
    return { ok, reason: text || 'no open file' };
  } catch (error) {
    return { ok: false, reason: error.cause?.code ?? error.message };
  }
}

const isEntrypoint =
  Boolean(process.argv[1]) &&
  import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href;

if (isEntrypoint) {
  const result = await probePenpot();
  console.log(`${result.ok ? 'ok' : 'down'}: ${result.reason}`);
  process.exit(result.ok ? 0 : result.configError ? 2 : 1);
}
