import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { resolvePenpotUrl } from '../skills/ume-design/scripts/probe.mjs';

const PROBE_SCRIPT = new URL('../skills/ume-design/scripts/probe.mjs', import.meta.url).pathname;

async function withTempHome(run) {
  const home = await mkdtemp(join(tmpdir(), 'ume-design-probe-'));
  try {
    return await run(home);
  } finally {
    await rm(home, { recursive: true, force: true });
  }
}

test('PENPOT_MCP_URL overrides config files', async () => {
  await withTempHome(async (home) => {
    await writeFile(
      join(home, '.claude.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://claude.example/mcp' } } }),
    );
    const result = resolvePenpotUrl({ HOME: home, PENPOT_MCP_URL: 'http://override.example/mcp' });
    assert.deepEqual(result, { url: 'http://override.example/mcp' });
  });
});

test('PENPOT_MCP_CONFIG reads JSON or TOML without falling back', async () => {
  await withTempHome(async (home) => {
    await mkdir(join(home, '.gemini/config'), { recursive: true });
    await writeFile(
      join(home, '.gemini/config/mcp_config.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://gemini.example/mcp' } } }),
    );
    const customJson = join(home, 'custom.json');
    await writeFile(
      customJson,
      JSON.stringify({ mcpServers: { penpot: { url: 'http://custom-json.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home, PENPOT_MCP_CONFIG: customJson }), {
      url: 'http://custom-json.example/mcp',
    });

    const customToml = join(home, 'custom.toml');
    await writeFile(customToml, '[mcp_servers.penpot]\nurl = "http://custom-toml.example/mcp"\n');
    assert.deepEqual(resolvePenpotUrl({ HOME: home, PENPOT_MCP_CONFIG: customToml }), {
      url: 'http://custom-toml.example/mcp',
    });

    const missing = resolvePenpotUrl({ HOME: home, PENPOT_MCP_CONFIG: join(home, 'missing.json') });
    assert.equal(missing.url, undefined);
    assert.match(missing.error, /missing\.json/);
  });
});

test('default resolution discovers Claude JSON, Codex TOML, Gemini JSON, OpenCode JSON, and Cursor JSON', async () => {
  await withTempHome(async (home) => {
    await mkdir(join(home, '.cursor'), { recursive: true });
    await writeFile(
      join(home, '.cursor/mcp.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://cursor.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://cursor.example/mcp' });

    await mkdir(join(home, '.config/opencode'), { recursive: true });
    await writeFile(
      join(home, '.config/opencode/opencode.json'),
      JSON.stringify({ mcp: { penpot: { type: 'remote', url: 'http://opencode.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://opencode.example/mcp' });

    await mkdir(join(home, '.gemini/config'), { recursive: true });
    await writeFile(
      join(home, '.gemini/config/mcp_config.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://gemini.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://gemini.example/mcp' });

    await mkdir(join(home, '.codex'), { recursive: true });
    await writeFile(
      join(home, '.codex/config.toml'),
      '[mcp_servers.other]\nurl = "http://other.example/mcp"\n\n[mcp_servers.penpot]\nurl = "http://codex.example/mcp" # comment\n',
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://codex.example/mcp' });

    await writeFile(
      join(home, '.claude.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://claude.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://claude.example/mcp' });
  });
});

test('default resolution skips configs without a penpot entry and honors XDG_CONFIG_HOME', async () => {
  await withTempHome(async (home) => {
    const xdg = join(home, 'xdg');
    await writeFile(join(home, '.claude.json'), JSON.stringify({ mcpServers: {} }));
    await mkdir(join(home, '.codex'), { recursive: true });
    await writeFile(join(home, '.codex/config.toml'), '[mcp_servers.other]\nurl = "http://other.example/mcp"\n');
    await mkdir(join(xdg, 'opencode'), { recursive: true });
    await writeFile(
      join(xdg, 'opencode/opencode.json'),
      JSON.stringify({ mcp: { penpot: { url: 'http://xdg-opencode.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home, XDG_CONFIG_HOME: xdg }), {
      url: 'http://xdg-opencode.example/mcp',
    });
  });
});

test('CLI exits with code 2 when no default config defines penpot', async () => {
  await withTempHome(async (home) => {
    let status = 0;
    let output = '';
    try {
      execFileSync(process.execPath, [PROBE_SCRIPT], {
        env: { PATH: process.env.PATH ?? '', HOME: home },
        encoding: 'utf8',
      });
    } catch (error) {
      status = error.status;
      output = `${error.stdout ?? ''}${error.stderr ?? ''}`;
    }
    assert.equal(status, 2);
    assert.match(output, /\.claude\.json/);
    assert.match(output, /config\.toml/);
    assert.match(output, /mcp_config\.json/);
    assert.match(output, /opencode\.json/);
    assert.match(output, /\.cursor\/mcp\.json/);
  });
});
