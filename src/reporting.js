import {
  browserApiErrorsIntegration,
  dedupeIntegration,
  eventFiltersIntegration,
  functionToStringIntegration,
  globalHandlersIntegration,
  init,
  linkedErrorsIntegration,
} from '@sentry/browser';

// Since SDK 11 every category is collected unless turned off.
const NO_PERSONAL_DATA = {
  userInfo: false,
  cookies: false,
  httpHeaders: false,
  httpBodies: [],
  urlQueryParams: false,
  stackFrameVariables: false,
};

/** Sends errors to GlitchTip: what broke and where in the code, nothing about the visitor. */
export function startReporting({ dsn, release, siteOrigin, transport }) {
  if (!dsn?.trim()) return false;
  init({
    dsn: dsn.trim(),
    release: release || undefined,
    transport,
    dataCollection: NO_PERSONAL_DATA,
    // Listed by hand: the defaults add console output, sessions, the address and the browser.
    defaultIntegrations: false,
    integrations: [
      eventFiltersIntegration(),
      functionToStringIntegration(),
      browserApiErrorsIntegration(),
      globalHandlersIntegration(),
      linkedErrorsIntegration(),
      dedupeIntegration(),
    ],
    allowUrls: [siteOrigin],
    initialScope: { tags: { component: 'web' } },
  });
  return true;
}
