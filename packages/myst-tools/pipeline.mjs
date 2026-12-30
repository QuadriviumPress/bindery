// Execute Bindery's resolved profile with the book's pinned tools and npm hooks.
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { resolve, delimiter } from 'node:path';

export function pipeline(task, contract, preview = false) {
  if (!['build', 'check', 'deploy', 'start'].includes(task)) throw Error('Invalid pipeline');
  const { scripts } = JSON.parse(readFileSync('package.json'));
  const stages = contract.split(' && ').map(command => command.split(' '));
  if (scripts['pre' + task]) stages.unshift(['npm', 'run', 'pre' + task]);
  if (scripts['post' + task]) stages.push(['npm', 'run', 'post' + task]);
  if (preview) return console.log(JSON.stringify(stages));
  run(stages);
}

export function run(stages) {
  const env = { ...process.env, PATH: resolve('node_modules/.bin') + delimiter + process.env.PATH };
  for (const [program, ...args] of stages) {
    const result = spawnSync(program, args, { stdio: 'inherit', env });
    if (result.error) throw result.error;
    if (result.status !== 0) throw Error('Failed stage ' + [program, ...args].join(' '));
  }
}

/** Keep MyST flags separate from post-processing and fail on unknown options. */
export function siteStages(args) {
  const stages = [['myst', 'build', '--html']];
  for (const arg of args) {
    if (['--strict', '--check-links'].includes(arg)) stages[0].push(arg);
    else if (arg === '--execute') stages[0].push('--execute', '--execute-parallel', '4');
    else if (!['--rendered', '--copy-exports'].includes(arg)) throw Error('Unknown site option ' + arg);
  }
  if (args.includes('--rendered')) stages.push(['myst-tools', 'rendered']);
  if (args.includes('--copy-exports')) stages.push(['npm', 'run', 'copy-exports']);
  return [...stages, ['myst-tools', 'pwa'], ['myst-tools', 'check-site']];
}
