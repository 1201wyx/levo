<template>
  <div class="max-w-5xl mx-auto space-y-8 pb-24 text-amber-900">
    <header class="bg-white rounded-3xl border border-amber-100 shadow-xl p-8">
      <div class="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h2 class="text-2xl font-black text-amber-950 tracking-tight">系统公告</h2>
          <p class="mt-1 text-sm text-amber-600 font-medium">查看最新系统提示与公告</p>
        </div>
        <button @click="fetchItems" :disabled="loading" class="px-4 py-2.5 rounded-xl text-sm font-bold bg-amber-100 text-amber-800 border border-amber-200 hover:bg-amber-200 transition-all disabled:opacity-50">
          <span v-if="loading">刷新中...</span>
          <span v-else>刷新</span>
        </button>
      </div>
    </header>

    <div v-if="error" class="bg-red-50 border border-red-100 text-red-700 px-4 py-3 rounded-2xl text-sm font-medium">
      {{ error }}
    </div>

    <section class="bg-white rounded-3xl border border-amber-100 shadow-lg overflow-hidden">
      <div v-if="!items.length && !loading" class="px-8 py-14 text-center text-amber-500 font-medium">暂无公告</div>
      <div v-else class="divide-y divide-amber-50">
        <div v-for="a in items" :key="a.id" class="px-8 py-6 hover:bg-amber-50/40 transition-colors">
          <div class="flex items-center justify-between gap-4 flex-wrap">
            <div class="flex items-center gap-2 flex-wrap">
              <span v-if="a.pinned" class="px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">置顶</span>
              <span :class="levelPill(a.level)">{{ a.level }}</span>
              <div class="text-lg font-black text-amber-950">{{ a.title }}</div>
            </div>
            <div class="text-xs text-amber-500 font-bold">{{ formatDate(a.created_at) }}</div>
          </div>
          <div class="mt-3 text-sm text-amber-800 leading-relaxed whitespace-pre-wrap">{{ a.content }}</div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../lib/api'

const loading = ref(false)
const error = ref('')
const items = ref([])

const formatDate = (v) => {
  if (!v) return '-'
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v)
  return d.toLocaleString()
}

const levelPill = (level) => {
  const l = String(level || '').toLowerCase()
  if (l === 'warning') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-200'
  if (l === 'error') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100'
  if (l === 'success') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100'
  return 'px-2.5 py-1 rounded-full text-xs font-bold bg-slate-50 text-slate-700 border border-slate-100'
}

const fetchItems = async () => {
  loading.value = true
  error.value = ''
  try {
    const res = await api.get('/api/v1/announcements')
    items.value = res.data.items ?? []
  } catch (e) {
    error.value = e.response?.data?.detail || '加载公告失败'
  } finally {
    loading.value = false
  }
}

onMounted(fetchItems)
</script>

