<template>
  <div class="max-w-6xl mx-auto space-y-8 pb-24 text-amber-900">
    <header class="bg-white rounded-3xl border border-amber-100 shadow-xl p-8">
      <div class="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h2 class="text-2xl font-black text-amber-950 tracking-tight">历史记录</h2>
          <p class="mt-1 text-sm text-amber-600 font-medium">查看你生成与分析过的音乐记录</p>
        </div>
        <button @click="refresh" :disabled="loading" class="px-4 py-2.5 rounded-xl text-sm font-bold bg-amber-100 text-amber-800 border border-amber-200 hover:bg-amber-200 transition-all disabled:opacity-50">
          <span v-if="loading">刷新中...</span>
          <span v-else>刷新</span>
        </button>
      </div>
    </header>

    <div class="flex items-center justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-2">
        <button @click="activeTab = 'generations'" :class="tabClass(activeTab === 'generations')">生成记录</button>
        <button @click="activeTab = 'analyses'" :class="tabClass(activeTab === 'analyses')">分析记录</button>
      </div>
      <div class="flex items-center gap-3 flex-wrap justify-end">
        <label v-if="activeTab === 'generations'" class="flex items-center gap-2 cursor-pointer text-sm font-bold text-amber-800">
          <input type="checkbox" v-model="onlyFavorites" @change="refresh" class="w-4 h-4 text-amber-600 border-amber-300 rounded focus:ring-amber-500">
          只看收藏 ❤️
        </label>

        <div v-if="activeTab === 'generations'" class="flex items-center gap-2">
          <span class="text-xs font-bold text-amber-700">已选 {{ selectedGenIds.length }} 条</span>
          <button @click="downloadGenerationsZip" :disabled="selectedGenIds.length === 0" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">下载ZIP</button>
          <button @click="batchDeleteGenerations" :disabled="selectedGenIds.length === 0" class="px-3 py-2 rounded-lg text-xs font-bold bg-red-50 border border-red-200 text-red-700 hover:bg-red-100 disabled:opacity-50">批量删除</button>
          <button @click="clearGenSelection" :disabled="selectedGenIds.length === 0" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">清空</button>
        </div>

        <div v-else class="flex items-center gap-2">
          <span class="text-xs font-bold text-amber-700">已选 {{ selectedAnaIds.length }} 条</span>
          <button @click="downloadAnalysesZip" :disabled="selectedAnaIds.length === 0" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">下载ZIP</button>
          <button @click="batchDeleteAnalyses" :disabled="selectedAnaIds.length === 0" class="px-3 py-2 rounded-lg text-xs font-bold bg-red-50 border border-red-200 text-red-700 hover:bg-red-100 disabled:opacity-50">批量删除</button>
          <button @click="clearAnaSelection" :disabled="selectedAnaIds.length === 0" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">清空</button>
        </div>
      </div>
    </div>

    <div v-if="error" class="bg-red-50 border border-red-100 text-red-700 px-4 py-3 rounded-2xl text-sm font-medium">
      {{ error }}
    </div>

    <section v-if="activeTab === 'generations'" class="bg-white rounded-3xl border border-amber-100 shadow-lg overflow-hidden">
      <div class="overflow-x-auto">
        <table class="min-w-full text-sm">
          <thead class="bg-amber-50/60 border-b border-amber-100">
            <tr class="text-left text-amber-700">
              <th class="px-6 py-4 font-black w-10">
                <input type="checkbox" :checked="allGenSelected" @change="toggleSelectAllGen" class="w-4 h-4 text-amber-600 border-amber-300 rounded focus:ring-amber-500">
              </th>
              <th class="px-6 py-4 font-black">ID</th>
              <th class="px-6 py-4 font-black min-w-[240px]">名称</th>
              <th class="px-6 py-4 font-black">状态</th>
              <th class="px-6 py-4 font-black">提示词</th>
              <th class="px-6 py-4 font-black">音频</th>
              <th class="px-6 py-4 font-black">创建时间</th>
              <th class="px-6 py-4 font-black text-center">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="g in generations" :key="g.id" class="border-b border-amber-50 hover:bg-amber-50/40 transition-colors">
              <td class="px-6 py-4">
                <input type="checkbox" :value="g.id" v-model="selectedGenIds" class="w-4 h-4 text-amber-600 border-amber-300 rounded focus:ring-amber-500">
              </td>
              <td class="px-6 py-4 font-semibold text-amber-900">{{ g.id }}</td>
              <td class="px-6 py-4 text-amber-900 font-semibold min-w-[240px] w-[280px]" :title="g.title || `作品 #${g.id}`">
                <div class="whitespace-normal break-words">{{ g.title || `作品 #${g.id}` }}</div>
              </td>
              <td class="px-6 py-4">
                <span :class="statusPillClass(g.task_status)">{{ g.task_status }}</span>
              </td>
              <td class="px-6 py-4 text-amber-900 max-w-[520px]">
                <div class="line-clamp-3 break-words" :title="g.prompt_text">{{ g.prompt_text }}</div>
              </td>
              <td class="px-6 py-4">
                <audio v-if="g.audio_url" controls preload="none" :src="absoluteUrl(g.audio_url)" class="h-8 w-56" @play="handleAudioPlay"></audio>
                <span v-else class="text-xs text-amber-500 font-medium">暂无</span>
              </td>
              <td class="px-6 py-4 text-amber-700">{{ formatDate(g.created_at) }}</td>
              <td class="px-6 py-4 text-center">
                <div class="flex items-center justify-center gap-2 whitespace-nowrap">
                  <a v-if="g.audio_url" :href="absoluteUrl(g.audio_url)" download class="px-2 py-1 rounded-lg text-xs font-bold bg-amber-50 border border-amber-200 text-amber-800 hover:bg-amber-100">下载</a>
                  <button @click="downloadGenerationPackage(g)" :disabled="!g.audio_url" class="px-2 py-1 rounded-lg text-xs font-bold bg-amber-50 border border-amber-200 text-amber-800 hover:bg-amber-100 disabled:opacity-50">作品包</button>
                  <button @click="goAnalyzeGeneration(g)" :disabled="!g.audio_url" class="px-2 py-1 rounded-lg text-xs font-bold bg-amber-50 border border-amber-200 text-amber-800 hover:bg-amber-100 disabled:opacity-50">识别</button>
                  <button @click="renameGeneration(g)" class="px-2 py-1 rounded-lg text-xs font-bold bg-amber-50 border border-amber-200 text-amber-800 hover:bg-amber-100">重命名</button>
                  <button @click="deleteGeneration(g)" class="px-2 py-1 rounded-lg text-xs font-bold bg-red-50 border border-red-200 text-red-700 hover:bg-red-100">删除</button>
                  <button 
                    @click="toggleFavorite(g)" 
                    class="p-2 rounded-full hover:bg-amber-100 transition-colors focus:outline-none"
                    :title="g.is_favorited ? '取消收藏' : '加入收藏'"
                  >
                    <svg v-if="g.is_favorited" class="w-5 h-5 text-red-500" fill="currentColor" viewBox="0 0 24 24"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>
                    <svg v-else class="w-5 h-5 text-amber-300 hover:text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z"/></svg>
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!generations.length && !loading">
              <td colspan="8" class="px-6 py-10 text-center text-amber-500 font-medium">暂无生成记录</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="flex items-center justify-between px-6 py-4 bg-amber-50/40">
        <div class="flex items-center gap-3 flex-wrap text-xs text-amber-700 font-medium">
          <span>总数：{{ generationsTotal }}</span>
          <span>第 {{ genPage }} / {{ genTotalPages }} 页</span>
          <label class="flex items-center gap-2">
            每页
            <select v-model.number="genLimit" @change="resetGenPage" class="px-2 py-1 rounded-lg bg-white border border-amber-200 text-amber-800">
              <option :value="10">10</option>
              <option :value="20">20</option>
              <option :value="50">50</option>
            </select>
          </label>
        </div>
        <div class="flex items-center gap-2 flex-wrap">
          <button @click="prevGen" :disabled="genSkip <= 0 || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">上一页</button>
          <button @click="nextGen" :disabled="genSkip + genLimit >= generationsTotal || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">下一页</button>
          <div class="flex items-center gap-2">
            <span class="text-xs font-bold text-amber-700">跳转</span>
            <input v-model="genGoto" inputmode="numeric" class="w-16 px-2 py-2 rounded-lg text-xs bg-white border border-amber-200 text-amber-800" />
            <button @click="gotoGen" :disabled="loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">确定</button>
          </div>
        </div>
      </div>
    </section>

    <section v-else class="bg-white rounded-3xl border border-amber-100 shadow-lg overflow-hidden">
      <div class="overflow-x-auto">
        <table class="min-w-full text-sm">
          <thead class="bg-amber-50/60 border-b border-amber-100">
            <tr class="text-left text-amber-700">
              <th class="px-6 py-4 font-black w-10">
                <input type="checkbox" :checked="allAnaSelected" @change="toggleSelectAllAna" class="w-4 h-4 text-amber-600 border-amber-300 rounded focus:ring-amber-500">
              </th>
              <th class="px-6 py-4 font-black">ID</th>
              <th class="px-6 py-4 font-black">情绪</th>
              <th class="px-6 py-4 font-black min-w-[240px]">标签</th>
              <th class="px-6 py-4 font-black min-w-[320px]">描述词</th>
              <th class="px-6 py-4 font-black">音频</th>
              <th class="px-6 py-4 font-black">来源</th>
              <th class="px-6 py-4 font-black">时间</th>
              <th class="px-6 py-4 font-black text-center">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in analyses" :key="a.id" class="border-b border-amber-50 hover:bg-amber-50/40 transition-colors">
              <td class="px-6 py-4">
                <input type="checkbox" :value="a.id" v-model="selectedAnaIds" class="w-4 h-4 text-amber-600 border-amber-300 rounded focus:ring-amber-500">
              </td>
              <td class="px-6 py-4 font-semibold text-amber-900">{{ a.id }}</td>
              <td class="px-6 py-4">
                <span class="px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-200">{{ a.emotion_label }}</span>
              </td>
              <td class="px-6 py-4 text-amber-900">
                <div class="flex flex-wrap gap-2">
                  <span v-for="t in topMoodTags(a)" :key="t" class="px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200">
                    {{ t }}
                  </span>
                  <span v-if="topMoodTags(a).length === 0" class="text-xs text-amber-500 font-medium">—</span>
                </div>
              </td>
              <td class="px-6 py-4 text-amber-900 max-w-[520px]">
                <div class="line-clamp-2 break-words" :title="a.descriptions || ''">{{ a.descriptions || '—' }}</div>
              </td>
              <td class="px-6 py-4">
                <audio controls preload="none" :src="absoluteUrl(a.audio_source_url)" class="h-8 w-56" @play="handleAudioPlay"></audio>
              </td>
              <td class="px-6 py-4">
                <a :href="absoluteUrl(a.audio_source_url)" target="_blank" class="text-xs font-bold text-amber-600 hover:text-amber-800 underline underline-offset-4">
                  {{ sourceLabel(a) }}
                </a>
              </td>
              <td class="px-6 py-4 text-amber-700">{{ formatDate(a.created_at) }}</td>
              <td class="px-6 py-4 text-center">
                <div class="flex items-center justify-center gap-2 whitespace-nowrap">
                  <a v-if="a.audio_source_url" :href="absoluteUrl(a.audio_source_url)" download class="px-2 py-1 rounded-lg text-xs font-bold bg-amber-50 border border-amber-200 text-amber-800 hover:bg-amber-100">下载</a>
                  <button @click="deleteAnalysis(a)" class="px-2 py-1 rounded-lg text-xs font-bold bg-red-50 border border-red-200 text-red-700 hover:bg-red-100">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!analyses.length && !loading">
              <td colspan="9" class="px-6 py-10 text-center text-amber-500 font-medium">暂无分析记录</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="flex items-center justify-between px-6 py-4 bg-amber-50/40">
        <div class="flex items-center gap-3 flex-wrap text-xs text-amber-700 font-medium">
          <span>总数：{{ analysesTotal }}</span>
          <span>第 {{ anaPage }} / {{ anaTotalPages }} 页</span>
          <label class="flex items-center gap-2">
            每页
            <select v-model.number="anaLimit" @change="resetAnaPage" class="px-2 py-1 rounded-lg bg-white border border-amber-200 text-amber-800">
              <option :value="10">10</option>
              <option :value="20">20</option>
              <option :value="50">50</option>
            </select>
          </label>
        </div>
        <div class="flex items-center gap-2 flex-wrap">
          <button @click="prevAna" :disabled="anaSkip <= 0 || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">上一页</button>
          <button @click="nextAna" :disabled="anaSkip + anaLimit >= analysesTotal || loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">下一页</button>
          <div class="flex items-center gap-2">
            <span class="text-xs font-bold text-amber-700">跳转</span>
            <input v-model="anaGoto" inputmode="numeric" class="w-16 px-2 py-2 rounded-lg text-xs bg-white border border-amber-200 text-amber-800" />
            <button @click="gotoAna" :disabled="loading" class="px-3 py-2 rounded-lg text-xs font-bold bg-white border border-amber-200 text-amber-800 hover:bg-amber-50 disabled:opacity-50">确定</button>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../lib/api'
import { useRouter } from 'vue-router'

const activeTab = ref('generations')
const loading = ref(false)
const error = ref('')
const onlyFavorites = ref(false)

const generations = ref([])
const generationsTotal = ref(0)
const genSkip = ref(0)
const genLimit = ref(20)
const genGoto = ref('')
const selectedGenIds = ref([])

const analyses = ref([])
const analysesTotal = ref(0)
const anaSkip = ref(0)
const anaLimit = ref(20)
const anaGoto = ref('')
const selectedAnaIds = ref([])
const router = useRouter()

const base = computed(() => import.meta.env.VITE_API_BASE ?? '')

const absoluteUrl = (url) => {
  if (!url) return ''
  if (url.startsWith('http://') || url.startsWith('https://')) return url
  return `${base.value}${url}`
}

const allGenSelected = computed(() => {
  const ids = (generations.value || []).map((x) => x.id)
  if (ids.length === 0) return false
  const set = new Set((selectedGenIds.value || []).map((x) => Number(x)))
  return ids.every((id) => set.has(Number(id)))
})

const allAnaSelected = computed(() => {
  const ids = (analyses.value || []).map((x) => x.id)
  if (ids.length === 0) return false
  const set = new Set((selectedAnaIds.value || []).map((x) => Number(x)))
  return ids.every((id) => set.has(Number(id)))
})

const genTotalPages = computed(() => {
  const total = Number(generationsTotal.value || 0)
  const size = Math.max(1, Number(genLimit.value || 20))
  return Math.max(1, Math.ceil(total / size))
})

const genPage = computed(() => {
  const size = Math.max(1, Number(genLimit.value || 20))
  return Math.floor(Number(genSkip.value || 0) / size) + 1
})

const anaTotalPages = computed(() => {
  const total = Number(analysesTotal.value || 0)
  const size = Math.max(1, Number(anaLimit.value || 20))
  return Math.max(1, Math.ceil(total / size))
})

const anaPage = computed(() => {
  const size = Math.max(1, Number(anaLimit.value || 20))
  return Math.floor(Number(anaSkip.value || 0) / size) + 1
})

let activeAudioEl = null

const handleAudioPlay = (event) => {
  const el = event?.target
  if (!el) return
  if (activeAudioEl && activeAudioEl !== el) {
    try {
      activeAudioEl.pause()
      activeAudioEl.currentTime = 0
    } catch (e) {}
  }
  activeAudioEl = el
}

const stopActiveAudio = () => {
  if (!activeAudioEl) return
  try {
    activeAudioEl.pause()
    activeAudioEl.currentTime = 0
  } catch (e) {}
  activeAudioEl = null
}

const toggleSelectAllGen = () => {
  const ids = (generations.value || []).map((x) => x.id)
  const set = new Set((selectedGenIds.value || []).map((x) => Number(x)))
  if (allGenSelected.value) {
    for (const id of ids) set.delete(Number(id))
  } else {
    for (const id of ids) set.add(Number(id))
  }
  selectedGenIds.value = Array.from(set)
}

const toggleSelectAllAna = () => {
  const ids = (analyses.value || []).map((x) => x.id)
  const set = new Set((selectedAnaIds.value || []).map((x) => Number(x)))
  if (allAnaSelected.value) {
    for (const id of ids) set.delete(Number(id))
  } else {
    for (const id of ids) set.add(Number(id))
  }
  selectedAnaIds.value = Array.from(set)
}

const clearGenSelection = () => {
  selectedGenIds.value = []
}

const clearAnaSelection = () => {
  selectedAnaIds.value = []
}

const downloadBlob = (blob, filename) => {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const downloadGenerationsZip = async () => {
  if (selectedGenIds.value.length === 0) return
  try {
    const res = await api.post('/api/v1/history/generations/zip', { ids: selectedGenIds.value }, { responseType: 'blob' })
    downloadBlob(res.data, `generations_${Date.now()}.zip`)
  } catch (e) {
    error.value = e.response?.data?.detail || '下载失败'
  }
}

const downloadGenerationPackage = async (g) => {
  if (!g?.id || !g?.audio_url) return
  try {
    const res = await api.get(`/api/v1/history/generations/${g.id}/package`, { responseType: 'blob' })
    const name = (g.title || `generation_${g.id}`).replace(/[<>:"/\\|?*\n\r\t]+/g, '_').trim()
    downloadBlob(res.data, `${name || 'work'}_${g.id}_package.zip`)
  } catch (e) {
    error.value = e.response?.data?.detail || '下载失败'
  }
}

const downloadAnalysesZip = async () => {
  if (selectedAnaIds.value.length === 0) return
  try {
    const res = await api.post('/api/v1/history/analyses/zip', { ids: selectedAnaIds.value }, { responseType: 'blob' })
    downloadBlob(res.data, `analyses_${Date.now()}.zip`)
  } catch (e) {
    error.value = e.response?.data?.detail || '下载失败'
  }
}

const batchDeleteGenerations = async () => {
  if (selectedGenIds.value.length === 0) return
  const ok = window.confirm(`确认批量删除 ${selectedGenIds.value.length} 条生成记录吗？这会同时删除相关音频和关联识别记录。`)
  if (!ok) return
  try {
    await api.post('/api/v1/history/generations/batch-delete', { ids: selectedGenIds.value })
    clearGenSelection()
    await refresh()
  } catch (e) {
    error.value = e.response?.data?.detail || '删除失败'
  }
}

const batchDeleteAnalyses = async () => {
  if (selectedAnaIds.value.length === 0) return
  const ok = window.confirm(`确认批量删除 ${selectedAnaIds.value.length} 条分析记录吗？`)
  if (!ok) return
  try {
    await api.post('/api/v1/history/analyses/batch-delete', { ids: selectedAnaIds.value })
    clearAnaSelection()
    await refresh()
  } catch (e) {
    error.value = e.response?.data?.detail || '删除失败'
  }
}

const formatDate = (v) => {
  if (!v) return '-'
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v)
  return d.toLocaleString()
}

const topMoodTags = (a) => {
  const raw = a?.mood_tags
  if (!Array.isArray(raw)) return []
  const out = []
  for (const x of raw) {
    if (typeof x === 'string') {
      const t = String(x).trim()
      if (t) out.push(t)
      continue
    }
    if (x && typeof x === 'object') {
      const tag = String(x.tag || '').trim()
      const score = x.score
      const scoreText = typeof score === 'number' ? `${Math.round(score)}` : (String(score || '').trim() || '')
      if (!tag) continue
      out.push(scoreText ? `${tag}(${scoreText})` : tag)
    }
  }
  return out.slice(0, 4)
}

const tabClass = (active) => {
  return active
    ? 'px-4 py-2 rounded-xl text-sm font-bold bg-amber-500 text-white shadow shadow-amber-200'
    : 'px-4 py-2 rounded-xl text-sm font-bold bg-white text-amber-800 border border-amber-200 hover:bg-amber-50'
}

const statusPillClass = (status) => {
  const s = String(status || '').toLowerCase()
  if (s === 'completed') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100'
  if (s === 'processing') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-200'
  if (s === 'failed') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100'
  return 'px-2.5 py-1 rounded-full text-xs font-bold bg-slate-50 text-slate-700 border border-slate-100'
}

const sourceLabel = (a) => {
  if (a.generation_id) return `生成#${a.generation_id}`
  return '上传音频'
}

const fetchGenerations = async () => {
  const res = await api.get('/api/v1/history/generations', { 
    params: { 
      skip: genSkip.value, 
      limit: genLimit.value,
      only_favorites: onlyFavorites.value
    } 
  })
  generationsTotal.value = res.data.total ?? 0
  generations.value = res.data.items ?? []
}

const goAnalyzeGeneration = (g) => {
  if (!g?.audio_url) return
  router.push({
    path: '/emotion',
    query: {
      audio_url: g.audio_url,
      auto: '1',
      generation_id: String(g.id || ''),
      title: g.title || ''
    }
  })
}

const renameGeneration = async (g) => {
  const next = window.prompt('请输入新名称（最多120字符）', g.title || `作品 #${g.id}`)
  if (next === null) return
  const title = String(next).trim()
  if (!title) return
  try {
    await api.patch(`/api/v1/history/generations/${g.id}/title`, { title })
    g.title = title
  } catch (e) {
    error.value = e.response?.data?.detail || '重命名失败'
  }
}

const deleteGeneration = async (g) => {
  const ok = window.confirm(`确认删除「${g.title || `作品 #${g.id}`}」吗？这会同时删除相关音频和关联识别记录。`)
  if (!ok) return
  try {
    await api.delete(`/api/v1/history/generations/${g.id}`)
    await refresh()
  } catch (e) {
    error.value = e.response?.data?.detail || '删除失败'
  }
}

const toggleFavorite = async (g) => {
  try {
    if (g.is_favorited) {
      await api.delete(`/api/v1/history/favorites/${g.id}`)
      g.is_favorited = false
      if (onlyFavorites.value) {
        await refresh() // 刷新列表以移除取消收藏的项
      }
    } else {
      await api.post(`/api/v1/history/favorites/${g.id}`)
      g.is_favorited = true
    }
  } catch (e) {
    error.value = e.response?.data?.detail || '操作失败'
  }
}

const fetchAnalyses = async () => {
  const res = await api.get('/api/v1/history/analyses', { params: { skip: anaSkip.value, limit: anaLimit.value } })
  analysesTotal.value = res.data.total ?? 0
  analyses.value = res.data.items ?? []
}

const deleteAnalysis = async (a) => {
  const ok = window.confirm(`确认删除分析记录 #${a.id} 吗？`)
  if (!ok) return
  try {
    await api.delete(`/api/v1/history/analyses/${a.id}`)
    await refresh()
  } catch (e) {
    error.value = e.response?.data?.detail || '删除失败'
  }
}

const refresh = async () => {
  loading.value = true
  error.value = ''
  try {
    stopActiveAudio()
    await Promise.all([fetchGenerations(), fetchAnalyses()])
  } catch (e) {
    error.value = e.response?.data?.detail || '加载历史记录失败'
  } finally {
    loading.value = false
  }
}

const prevGen = async () => {
  genSkip.value = Math.max(0, genSkip.value - genLimit.value)
  await refresh()
}

const nextGen = async () => {
  genSkip.value = genSkip.value + genLimit.value
  await refresh()
}

const prevAna = async () => {
  anaSkip.value = Math.max(0, anaSkip.value - anaLimit.value)
  await refresh()
}

const nextAna = async () => {
  anaSkip.value = anaSkip.value + anaLimit.value
  await refresh()
}

const resetGenPage = async () => {
  genSkip.value = 0
  genGoto.value = ''
  await refresh()
}

const resetAnaPage = async () => {
  anaSkip.value = 0
  anaGoto.value = ''
  await refresh()
}

const gotoGen = async () => {
  const p = Number(String(genGoto.value || '').trim())
  if (!Number.isFinite(p) || p <= 0) return
  const page = Math.min(Math.max(1, Math.floor(p)), genTotalPages.value)
  genSkip.value = (page - 1) * Math.max(1, Number(genLimit.value || 20))
  await refresh()
}

const gotoAna = async () => {
  const p = Number(String(anaGoto.value || '').trim())
  if (!Number.isFinite(p) || p <= 0) return
  const page = Math.min(Math.max(1, Math.floor(p)), anaTotalPages.value)
  anaSkip.value = (page - 1) * Math.max(1, Number(anaLimit.value || 20))
  await refresh()
}

watch(activeTab, () => {
  error.value = ''
  clearGenSelection()
  clearAnaSelection()
  stopActiveAudio()
})

onMounted(refresh)
</script>
