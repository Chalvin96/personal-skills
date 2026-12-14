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

test('PENPOT_MCP_CONFIG reads only the specified file without falling back', async () => {
  await withTempHome(async (home) => {
    await mkdir(join(home, '.gemini/config'), { recursive: true });
    await writeFile(
      join(home, '.gemini/config/mcp_config.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://gemini.example/mcp' } } }),
    );
    const customPath = join(home, 'custom.json');
    await writeFile(
      customPath,
      JSON.stringify({ mcpServers: { penpot: { url: 'http://custom.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home, PENPOT_MCP_CONFIG: customPath }), {
      url: 'http://custom.example/mcp',
    });
    const missing = resolvePenpotUrl({ HOME: home, PENPOT_MCP_CONFIG: join(home, 'missing.json') });
    assert.equal(missing.url, undefined);
    assert.match(missing.error, /missing\.json/);
  });
});

test('default resolution prefers ~/.claude.json when it defines penpot', async () => {
  await withTempHome(async (home) => {
    await writeFile(
      join(home, '.claude.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://claude.example/mcp' } } }),
    );
    await mkdir(join(home, '.gemini/config'), { recursive: true });
    await writeFile(
      join(home, '.gemini/config/mcp_config.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://gemini.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://claude.example/mcp' });
  });
});

test('default resolution falls back to ~/.gemini/config/mcp_config.json when ~/.claude.json is absent', async () => {
  await withTempHome(async (home) => {
    await mkdir(join(home, '.gemini/config'), { recursive: true });
    await writeFile(
      join(home, '.gemini/config/mcp_config.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://gemini.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://gemini.example/mcp' });
  });
});

test('default resolution falls back to ~/.gemini/config/mcp_config.json when ~/.claude.json has no penpot entry', async () => {
  await withTempHome(async (home) => {
    await writeFile(join(home, '.claude.json'), JSON.stringify({ mcpServers: {} }));
    await mkdir(join(home, '.gemini/config'), { recursive: true });
    await writeFile(
      join(home, '.gemini/config/mcp_config.json'),
      JSON.stringify({ mcpServers: { penpot: { url: 'http://gemini.example/mcp' } } }),
    );
    assert.deepEqual(resolvePenpotUrl({ HOME: home }), { url: 'http://gemini.example/mcp' });
  });
});

test('CLI exits with code 2 when neither default config defines penpot', async () => {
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
    assert.match(output, /mcp_config\.json/);
  });
});
