/**
 * stack-patterns.mjs — 从 stack-profile + flavor-patterns 加载当前项目的规则模式
 *
 * 目的：让 hooks / 扫描脚本不再硬编码具体框架标识符；新增 flavor 只改 presets/flavor-patterns.json。
 * 无 profile 或无 catalog 时返回中性默认（只启用通用规则），保证向后兼容。
 */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

function readJson(file) {
  try {
    return existsSync(file) ? JSON.parse(readFileSync(file, 'utf-8')) : {};
  } catch {
    return {};
  }
}

/** 读取 flavor 签名目录（scan-project 用于识别技术栈） */
export function loadFlavorCatalog(root) {
  return readJson(join(root, '.agents', 'presets', 'flavor-patterns.json'));
}

/** 读取 stack-profile */
export function loadProfile(root) {
  return readJson(join(root, '.agents', 'stack-profile.json'));
}

const ARRAY_KEYS = [
  'forbiddenDirectApis', 'browserGlobals', 'routeConfigFiles', 'pageDirs',
  'generatedFiles', 'ormExts', 'migrationDirs', 'stateLibs',
];

/**
 * 合并当前 flavor 的规则模式。
 * 优先级：profile.stackPatterns（内联覆盖）> catalog.flavors[flavor] > 中性默认。
 */
export function loadStackPatterns(root) {
  const profile = loadProfile(root);
  const catalog = loadFlavorCatalog(root);
  const flavors = new Set(profile.flavors ?? []);

  const enhancements = new Set(profile.enhancements ?? []);
  const i18nRaw = profile.i18n && typeof profile.i18n === 'object' ? profile.i18n : null;
  const i18nEnabled = i18nRaw?.enabled !== undefined
    ? Boolean(i18nRaw.enabled)
    : enhancements.has('i18n');

  const themeRaw = profile.theme && typeof profile.theme === 'object' ? profile.theme : null;
  const themeEnabled = themeRaw?.enabled !== undefined
    ? Boolean(themeRaw.enabled)
    : enhancements.has('theme');

  const out = {
    flavors,
    enhancements,
    projectType: profile.projectType ?? null,
    clientForm: profile.clientForm ?? null,
    preset: profile.preset ?? null,
    componentExt: null,
    componentScriptStyle: null,
    nativeBridgeDir: null,
    i18n: {
      enabled: i18nEnabled,
      strict: Boolean(i18nRaw?.strict),
      ignorePaths: [
        '/i18n/', '/locales/', '/messages/', '.test.', '.spec.', '.stories.',
        ...(Array.isArray(i18nRaw?.ignorePaths) ? i18nRaw.ignorePaths : []),
      ],
    },
    theme: {
      enabled: themeEnabled,
      strict: Boolean(themeRaw?.strict),
      ignorePaths: [
        '/tokens', '/theme/', '.test.', '.spec.', '.stories.',
        ...(Array.isArray(themeRaw?.ignorePaths) ? themeRaw.ignorePaths : []),
      ],
    },
  };
  for (const k of ARRAY_KEYS) out[k] = [];

  const merge = (p) => {
    if (!p) return;
    for (const k of ARRAY_KEYS) {
      if (Array.isArray(p[k]) && p[k].length) out[k] = [...new Set([...out[k], ...p[k]])];
    }
    for (const k of ['componentExt', 'componentScriptStyle', 'nativeBridgeDir']) {
      if (p[k]) out[k] = p[k];
    }
  };

  for (const f of flavors) merge(catalog.flavors?.[f]);
  merge(profile.stackPatterns);

  return out;
}
