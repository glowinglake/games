// Not Delphi: starts the bots' A* worker (pathWorker.ts) with the tsx loader, because a worker started with
// execArgv '--import tsx' is loaded by Node's own type stripping, which cannot resolve imports without an extension.
import { register } from 'tsx/esm/api';

register();
await import('./pathWorker.ts');
