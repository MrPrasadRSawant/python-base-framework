import { buildSearchFilters, MAX_FILTER_CONDITIONS } from '@/components/advancedFilters.js'

export const EXCEPTION_FILTER_FIELDS = [
  { label: 'Request ID', value: 'request_id', type: 'identifier' },
  { label: 'HTTP status', value: 'status_code', type: 'number', integer: true, min: 100, max: 599 },
  { label: 'Error code', value: 'error_code', type: 'text' },
  { label: 'Exception type', value: 'exception_type', type: 'text' },
  { label: 'Route', value: 'route', type: 'text' },
  { label: 'Path', value: 'path', type: 'text' },
  { label: 'Method', value: 'method', type: 'text' },
  { label: 'Logger', value: 'logger', type: 'text' },
  { label: 'Environment', value: 'environment', type: 'text' },
  { label: 'Occurred on', value: 'occurred_on', type: 'date' },
]

const SEVERITY_FILTERS = {
  all: [],
  server: [{ field: 'status_code', op: 'gte', value: 500 }],
  client: [
    { field: 'status_code', op: 'gte', value: 400 },
    { field: 'status_code', op: 'lt', value: 500 },
  ],
}

// The API limit covers dialog conditions and severity filters together.
export const EXCEPTION_MAX_CONDITIONS =
  MAX_FILTER_CONDITIONS - Math.max(...Object.values(SEVERITY_FILTERS).map((f) => f.length))

export function buildExceptionFilters(conditions, severity = 'all') {
  return [
    ...buildSearchFilters(conditions, EXCEPTION_FILTER_FIELDS, EXCEPTION_MAX_CONDITIONS),
    ...SEVERITY_FILTERS[severity],
  ]
}
