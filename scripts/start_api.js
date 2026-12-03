import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const projectDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const windows = process.platform === 'win32';
const localPython = path.join(
  projectDir,
  windows ? '.venv/Scripts/python.exe' : '.venv/bin/python'
);

const candidates = [];
if (process.env.IDEA_ENHANCER_PYTHON?.trim()) {
  candidates.push({ command: process.env.IDEA_ENHANCER_PYTHON.trim(), prefix: [] });
}
if (existsSync(localPython)) candidates.push({ command: localPython, prefix: [] });
if (windows) {
  candidates.push({ command: 'py', prefix: ['-3.12'] });
  candidates.push({ command: 'python3', prefix: [] });
  candidates.push({ command: 'python', prefix: [] });
} else {
  candidates.push({ command: 'python3.12', prefix: [] });
  candidates.push({ command: 'python3', prefix: [] });
  candidates.push({ command: 'python', prefix: [] });
}

const selected = candidates.find(({ command, prefix }) => {
  const result = spawnSync(command, [...prefix, '--version'], { cwd: projectDir, stdio: 'ignore' });
  return !result.error && result.status === 0;
});

if (!selected) {
  console.error('Python was not found. Install Python 3.12 or set IDEA_ENHANCER_PYTHON to its executable path.');
  process.exit(127);
}

const api = spawn(
  selected.command,
  [...selected.prefix, '-m', 'uvicorn', 'src.main:app', '--host', '127.0.0.1', '--port', '8000'],
  { cwd: projectDir, stdio: 'inherit', env: process.env }
);

api.on('error', (error) => {
  console.error(`Could not start the API with ${selected.command}: ${error.message}`);
  process.exitCode = 1;
});
api.on('exit', (code, signal) => {
  process.exitCode = code ?? (signal ? 1 : 0);
});
