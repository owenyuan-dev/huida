#!/usr/bin/env node
/**
 * gen-extension-manifest.mjs — 生成 extensions.json
 *
 * 扫描 flavors / enhancements / plugins 的 skills 与 rules，并关联 preset，
 * 为第三方工具和文档站提供稳定的扩展清单。
 *
 * 用法：
 *   node shared/scripts/gen-extension-manifest.mjs
 *   node shared/scripts/gen-extension-manifest.mjs --check
 */
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..', '..');
const OUT = path.join(ROOT, 'extensions.json');
const CHECK = process.argv.includes('--check');

const KINDS = [
  { key: 'flavors', dir: 'flavors' },
  { key: 'enhancements', dir: 'enhancements' },
  { key: 'plugins', dir: 'plugins' },
];

function listDirs(dir) {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true })
    .filter(e => e.isDirectory())
    .map(e => e.name)
    .sort();
}

function listFiles(dir, re) {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true })
    .filter(e => e.isFile() && re.test(e.name))
    .map(e => e.name)
    .sort();
}

function loadPresets() {
  const file = path.join(ROOT, 'shared', 'presets', 'project-types.json');
  try {
    return JSON.parse(fs.readFileSync(file, 'utf-8')).presets || [];
  } catch {
    return [];
  }
}

const presets = loadPresets();
const manifest = { schemaVersion: 1 };

for (const kind of KINDS) {
  const entries = {};
  for (const name of listDirs(path.join(ROOT, kind.dir))) {
    const base = path.join(ROOT, kind.dir, name);
    const skills = listDirs(path.join(base, 'skills'))
      .filter(s => fs.existsSync(path.join(base, 'skills', s, 'SKILL.md')));
    const rules = listFiles(path.join(base, 'rules'), /\.(md|mdc)$/i);
    const entry = {
      path: `${kind.dir}/${name}`,
      skills,
      rules,
    };
    if (kind.key === 'flavors') {
      entry.presets = presets.filter(p => (p.stackFlavors || []).includes(name)).map(p => p.id).sort();
    }
    entries[name] = entry;
  }
  manifest[kind.key] = entries;
}

const rendered = JSON.stringify(manifest, null, 2) + '\n';
const current = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf-8').replace(/\r\n/g, '\n') : '';

if (CHECK) {
  if (current === rendered) {
    console.log('✓ extensions.json 与目录结构一致');
    process.exit(0);
  }
  console.error('✗ extensions.json 已漂移，请运行 node shared/scripts/gen-extension-manifest.mjs');
  process.exit(1);
}

fs.writeFileSync(OUT, rendered, 'utf-8');
const count = Object.values(manifest).reduce((n, v) => n + (typeof v === 'object' ? Object.keys(v).length : 0), 0);
console.log(`✓ 已写入 extensions.json（${count} 个扩展）`);
