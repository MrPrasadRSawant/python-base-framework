<template>
  <q-page class="app-page exception-page">
    <AppPageHeader
      title="Exception Analysis"
      subtitle="Investigate exception volume, severity, and affected requests."
    >
      <template #actions>
        <q-btn-toggle
          v-model="severity"
          unelevated
          no-caps
          toggle-color="primary"
          :options="severityOptions"
          aria-label="Filter exception severity"
        />
      </template>
    </AppPageHeader>

    <div class="exception-page__metrics">
      <article class="app-card exception-metric">
        <span>Total exceptions</span><strong>{{ totalCount.toLocaleString() }}</strong>
        <small>Across all matching records</small>
      </article>
      <article class="app-card exception-metric">
        <span>Server errors</span
        ><strong>{{ exceptionSummary.server_errors.toLocaleString() }}</strong>
        <small>HTTP 500+ · all matching records</small>
      </article>
      <article class="app-card exception-metric">
        <span>Client errors</span
        ><strong>{{ exceptionSummary.client_errors.toLocaleString() }}</strong>
        <small>HTTP 400–499 · all matching records</small>
      </article>
      <article class="app-card exception-metric">
        <span>Distinct error types</span
        ><strong>{{ exceptionSummary.distinct_types.toLocaleString() }}</strong>
        <small>Across all matching records</small>
      </article>
    </div>

    <AppTable
      :resource="exceptionsApi"
      :columns="columns"
      :filters="filters"
      fixed-layout
      sort-by="occurred_on"
      search-placeholder="Search error, type, path, or code"
      empty-icon="check_circle"
      empty-title="No exceptions found"
      empty-message="Try a different search or severity."
      @loaded="onLoaded"
      @row-click="openException"
    >
      <template #toolbar>
        <q-btn
          outline
          no-caps
          color="primary"
          icon="tune"
          label="Advanced filters"
          @click="advancedOpen = true"
        >
          <q-badge v-if="appliedConditions.length" color="primary" floating>
            {{ appliedConditions.length }}
          </q-badge>
        </q-btn>
      </template>
      <template #body-cell-status_code="props">
        <q-td :props="props"
          ><AppStatusChip
            :status="props.value >= 500 ? 'failed' : 'warning'"
            :label="String(props.value || '—')"
        /></q-td>
      </template>
      <template #body-cell-error_code="props">
        <q-td :props="props"
          ><code>{{ props.value || props.row.exception_type || 'Unhandled error' }}</code></q-td
        >
      </template>
      <template #body-cell-message="props">
        <q-td :props="props" class="exception-page__message">{{ props.value }}</q-td>
      </template>
      <template #body-cell-occurred_on="props">
        <q-td :props="props">{{ formatDate(props.value) }}</q-td>
      </template>
    </AppTable>

    <AppAdvancedFiltersDialog
      v-model="advancedOpen"
      description="Narrow exceptions by request, severity, source, or occurrence time."
      :fields="EXCEPTION_FILTER_FIELDS"
      :build-filters="buildExceptionFilters"
      :conditions="appliedConditions"
      :applied-count="appliedConditions.length"
      :max-conditions="EXCEPTION_MAX_CONDITIONS"
      @apply="applyFilters"
    />

    <q-dialog v-model="detailOpen">
      <q-card class="exception-detail">
        <q-card-section class="row items-start">
          <div class="col">
            <div class="text-h6">Exception details</div>
            <div class="text-caption text-app-muted">
              {{ detail?.exception_type || detail?.error_code || 'Recorded error' }}
            </div>
          </div>
          <q-btn flat round dense icon="close" aria-label="Close" @click="detailOpen = false" />
        </q-card-section>
        <q-separator />
        <q-card-section v-if="detail" class="exception-detail__body">
          <div class="exception-detail__facts">
            <div>
              <small>Occurred</small><strong>{{ formatDate(detail.occurred_on) }}</strong>
            </div>
            <div>
              <small>HTTP status</small><strong>{{ detail.status_code || '—' }}</strong>
            </div>
            <div>
              <small>Method and route</small
              ><strong>{{ detail.method || '—' }} {{ detail.route || detail.path || '' }}</strong>
            </div>
            <div>
              <small>Error code</small><strong>{{ detail.error_code || '—' }}</strong>
            </div>
          </div>
          <q-banner rounded class="exception-detail__message q-mt-md">{{
            detail.message
          }}</q-banner>
          <div v-if="detail.request_id" class="row items-center q-gutter-sm q-mt-md">
            <span class="text-caption text-app-muted">Request {{ detail.request_id }}</span>
            <q-btn
              v-if="auth.can('request_logs:read')"
              flat
              dense
              no-caps
              color="primary"
              label="Open request lifecycle"
              @click="openRequest(detail.request_id)"
            />
          </div>
          <section v-if="detail.traceback" class="q-mt-lg">
            <h3 class="text-subtitle2">Redacted traceback</h3>
            <pre class="exception-detail__trace">{{ detail.traceback }}</pre>
          </section>
        </q-card-section>
        <q-inner-loading :showing="detailLoading"
          ><q-spinner-dots size="36px" color="primary"
        /></q-inner-loading>
      </q-card>
    </q-dialog>
  </q-page>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import AppAdvancedFiltersDialog from '@/components/AppAdvancedFiltersDialog.vue'
import AppPageHeader from '@/components/AppPageHeader.vue'
import AppStatusChip from '@/components/AppStatusChip.vue'
import AppTable from '@/components/AppTable.vue'
import { useAuthStore } from '@/module/auth'

import { exceptionsApi, getException } from '../api.js'
import {
  buildExceptionFilters,
  EXCEPTION_FILTER_FIELDS,
  EXCEPTION_MAX_CONDITIONS,
} from '../filters.js'

const EMPTY_SUMMARY = { server_errors: 0, client_errors: 0, distinct_types: 0 }

const router = useRouter()
const auth = useAuthStore()
const severity = ref('all')
const advancedOpen = ref(false)
const appliedConditions = ref([])
const totalCount = ref(0)
const exceptionSummary = ref(EMPTY_SUMMARY)
const severityOptions = [
  { label: 'All events', value: 'all' },
  { label: 'Server errors', value: 'server' },
  { label: 'Client errors', value: 'client' },
]
const filters = computed(() => buildExceptionFilters(appliedConditions.value, severity.value))
const columns = [
  {
    name: 'occurred_on',
    label: 'Occurred',
    field: 'occurred_on',
    sortable: true,
    align: 'left',
    style: 'width: 17%',
  },
  {
    name: 'status_code',
    label: 'Status',
    field: 'status_code',
    sortable: true,
    align: 'left',
    style: 'width: 9%',
  },
  {
    name: 'error_code',
    label: 'Error code / type',
    field: 'error_code',
    sortable: true,
    align: 'left',
    style: 'width: 18%',
  },
  { name: 'route', label: 'Route', field: 'route', align: 'left', style: 'width: 20%' },
  { name: 'message', label: 'Message', field: 'message', align: 'left', style: 'width: 36%' },
]

function onLoaded(data) {
  totalCount.value = data.metadata.total_count ?? data.records.length
  exceptionSummary.value = data.metadata.summary ?? EMPTY_SUMMARY
}
function applyFilters(conditions) {
  appliedConditions.value = conditions
  advancedOpen.value = false
}
const dateFormatter = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium',
  timeStyle: 'medium',
})
function formatDate(value) {
  return value ? dateFormatter.format(new Date(value)) : '—'
}

const detailOpen = ref(false)
const detailLoading = ref(false)
const detail = ref(null)
async function openException(row) {
  detailOpen.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await getException(row.id)
  } finally {
    detailLoading.value = false
  }
}
function openRequest(id) {
  detailOpen.value = false
  router.push({ name: 'request-lifecycle', query: { requestId: id } })
}
</script>

<style scoped lang="scss">
.exception-page__metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--app-space-md);
  margin-bottom: var(--app-space-md);
}
.exception-metric {
  display: grid;
  gap: 6px;
  padding: var(--app-space-md) var(--app-space-lg);
}
.exception-metric span,
.exception-metric small {
  color: var(--app-text-muted);
  font-size: 12px;
}
.exception-metric strong {
  font-size: 27px;
  line-height: 1;
}
.exception-page__message {
  max-width: 360px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.exception-detail {
  width: min(760px, calc(100vw - 32px));
  max-height: calc(100vh - 32px);
  overflow: auto;
  border-radius: var(--app-radius-lg);
}
.exception-detail__body {
  padding: var(--app-space-lg);
}
.exception-detail__message {
  background: var(--app-surface-muted);
  color: var(--app-text);
}
.exception-detail__facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-md);
}
.exception-detail__facts div {
  display: grid;
  gap: 4px;
  min-width: 0;
}
.exception-detail__facts small {
  color: var(--app-text-muted);
}
.exception-detail__facts strong {
  overflow-wrap: anywhere;
  font-size: 13px;
}
.exception-detail__trace {
  max-height: 320px;
  overflow: auto;
  padding: var(--app-space-md);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-md);
  background: var(--app-surface-muted);
  font-size: 11px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
@media (max-width: 800px) {
  .exception-page__metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 480px) {
  .exception-page__metrics {
    grid-template-columns: 1fr 1fr;
  }
  .exception-metric {
    padding: var(--app-space-md);
  }
}
</style>
