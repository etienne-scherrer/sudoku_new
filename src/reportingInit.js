import { startReporting } from './reporting';

// Only the deploy sets both variables, so any other build reports nothing.
startReporting({
  dsn: import.meta.env.VITE_SENTRY_DSN,
  release: import.meta.env.VITE_SENTRY_RELEASE,
  siteOrigin: 'https://sudoku.etienne-scherrer.ch',
});
