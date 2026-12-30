import { captureException, close } from '@sentry/browser';
import { startReporting } from './reporting';

const DSN = 'https://0123456789abcdef0123456789abcdef@issues.example/1';
const SITE = 'https://sudoku.example';

let sent;

const outbox = () => ({
  send: async ([, items]) => {
    sent.push(...items.filter(([header]) => header.type === 'event').map(([, event]) => event));
    return {};
  },
  flush: async () => true,
});

const errorFrom = (url) => {
  const error = new Error('cells is undefined');
  error.stack = `Error: cells is undefined\n    at render (${url}:1:23)`;
  return error;
};

beforeEach(() => {
  sent = [];
  window.history.replaceState({}, '', '/?from=secret-query#secret-fragment');
  startReporting({ dsn: DSN, release: 'abc123', siteOrigin: SITE, transport: outbox });
});

afterEach(() => close());

test('reports an uncaught error with its place in the code', async () => {
  const error = errorFrom(`${SITE}/assets/index.js`);
  window.dispatchEvent(new ErrorEvent('error', { message: error.message, error }));
  await close();

  expect(sent).toHaveLength(1);
  expect(sent[0].exception.values[0]).toMatchObject({ type: 'Error', value: 'cells is undefined' });
  expect(sent[0].exception.values[0].stacktrace.frames).toHaveLength(1);
  expect(sent[0]).toMatchObject({ release: 'abc123', tags: { component: 'web' } });
});

test('says nothing about the visitor', async () => {
  console.log('secret-console');
  captureException(errorFrom(`${SITE}/assets/index.js`));
  await close();

  expect(sent).toHaveLength(1);
  const report = JSON.stringify(sent);
  expect(report).not.toContain('secret-');
  expect(report).not.toContain(navigator.userAgent);
  expect(sent[0].user).toBeUndefined();
});

test('ignores errors from browser extensions', async () => {
  captureException(errorFrom('moz-extension://1234/content.js'));
  await close();

  expect(sent).toEqual([]);
});

test('does not start without a DSN', () => {
  expect(startReporting({ dsn: undefined, siteOrigin: SITE })).toBe(false);
});
