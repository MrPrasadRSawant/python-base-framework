import { describe, expect, it } from 'vitest'

import { MAX_FILTER_CONDITIONS } from '@/components/advancedFilters.js'

import { buildExceptionFilters, EXCEPTION_MAX_CONDITIONS } from '../filters.js'

const status = (value, op = 'eq') => ({ field: 'status_code', op, value })
const requestId = (value) => ({ field: 'request_id', op: 'eq', value })

describe('exception filters', () => {
  it('sends numbers as numbers and adds the severity filter', () => {
    expect(buildExceptionFilters([status('503', 'lte')], 'server')).toEqual([
      { field: 'status_code', op: 'lte', value: 503 },
      { field: 'status_code', op: 'gte', value: 500 },
    ])
  })

  it.each(['', ' ', null, 'abc', '500.5', '-1', '600'])('rejects status %j', (value) => {
    expect(() => buildExceptionFilters([status(value)])).toThrow('HTTP status')
  })

  it('accepts a UUID request id and rejects anything else', () => {
    const id = '0192f5f0-0000-7000-8000-0000000000db'
    expect(buildExceptionFilters([requestId(` ${id} `)])).toEqual([requestId(id)])
    expect(() => buildExceptionFilters([requestId('abc')])).toThrow(
      'Enter a valid ID for Request ID.',
    )
  })

  it('never exceeds the API filter limit', () => {
    const conditions = Array(EXCEPTION_MAX_CONDITIONS).fill(status('500'))
    for (const severity of ['all', 'server', 'client']) {
      expect(buildExceptionFilters(conditions, severity).length).toBeLessThanOrEqual(
        MAX_FILTER_CONDITIONS,
      )
    }
    expect(() => buildExceptionFilters([...conditions, status('500')])).toThrow('Too many')
  })
})
