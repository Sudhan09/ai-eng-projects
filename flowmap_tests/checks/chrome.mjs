// Chrome's program (google-chrome, or where Windows installs it), and a page's URL from a plain path or a URL.
import { existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const places = process.platform === 'win32' ? ['ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'].map(v => join(process.env[v] || '', 'Google/Chrome/Application/chrome.exe')) : [];
export const CHROME = places.find(p => existsSync(p)) || 'google-chrome';
export const pageUrl = arg => {
  if (/^(https?|file):/.test(arg)) return arg;
  const [path, hash] = arg.split('#');
  return pathToFileURL(resolve(path)).href + (hash ? '#' + hash : '');
};
