<template>
  <div class="max-w-4xl mx-auto space-y-12 pb-24 text-amber-900">
    <header class="flex flex-col md:flex-row items-center gap-8 p-10 bg-white rounded-3xl border border-amber-100 shadow-xl">
      <div class="w-32 h-32 bg-amber-500 rounded-full flex items-center justify-center shadow-2xl shadow-amber-200 ring-4 ring-amber-100 overflow-hidden">
        <img v-if="me?.avatar_url" :src="me.avatar_url" class="w-full h-full object-cover" />
        <span v-else class="text-5xl font-black text-white uppercase">{{ me?.username?.[0] || 'U' }}</span>
      </div>
      <div class="flex-1 text-center md:text-left space-y-4">
        <h2 class="text-4xl font-black text-amber-950 tracking-tight">{{ me?.username || '' }}</h2>
        <div class="flex flex-wrap gap-4 justify-center md:justify-start">
          <div class="px-4 py-2 bg-amber-100 border border-amber-200 rounded-xl text-amber-700 text-sm font-bold tracking-widest uppercase">
            MBTI: {{ emotionData.mbti || '分析中...' }}
          </div>
          <div class="px-4 py-2 bg-amber-50 border border-amber-100 rounded-xl text-amber-600 text-sm font-bold">
            记录总数: {{ emotionData.total_tracks || 0 }}
          </div>
        </div>
        <p class="text-amber-700 leading-relaxed max-w-lg italic font-medium">
          基于您的创作和识别记录，我们为您绘制了专属的情感画像。
        </p>
        <p v-if="emotionData.summary" class="text-sm text-amber-800/90 leading-relaxed max-w-2xl">
          {{ emotionData.summary }}
        </p>
      </div>
    </header>

    <div v-if="loading" class="text-center py-12 text-amber-600 font-bold">
      加载中...
    </div>
    
    <div v-else-if="error" class="bg-red-50 border border-red-100 text-red-700 px-4 py-3 rounded-2xl text-sm font-medium">
      {{ error }}
    </div>

    <div v-else-if="emotionData.total_tracks === 0" class="bg-white p-12 rounded-3xl border border-amber-100 shadow-lg text-center space-y-4">
      <div class="text-amber-400 mb-4">
        <svg class="w-16 h-16 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" /></svg>
      </div>
      <p class="text-amber-600 text-lg font-bold">暂无历史情感数据，开始创作第一首曲目吧</p>
      <router-link to="/generate" class="inline-block px-6 py-2 bg-amber-500 text-white rounded-xl font-bold shadow-lg shadow-amber-200 hover:bg-amber-600 transition-colors">
        去创作
      </router-link>
    </div>

    <div v-else class="space-y-8">
      <section class="bg-white p-8 rounded-3xl border border-amber-100 shadow-lg space-y-5">
        <div class="flex items-center justify-between gap-4 flex-wrap">
          <h3 class="text-xl font-black text-amber-950 tracking-tight flex items-center gap-2">
            <svg class="w-5 h-5 text-amber-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.75 17L7 19.75 4.25 17" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4.25 7L7 4.25 9.75 7" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 12H9" /></svg>
            大模型画像
          </h3>
          <div class="flex items-center gap-3">
            <select v-model="selectedLlmModelId" class="px-4 py-2 rounded-xl border border-amber-200 bg-amber-50/50 text-amber-900 text-sm font-bold">
              <option v-if="llmModels.length === 0" value="">加载中...</option>
              <option v-for="m in llmModels" :key="m.id" :value="m.id">
                {{ m.model_name }} {{ m.is_default ? '(默认)' : '' }}
              </option>
            </select>
            <button @click="generateLlmPortrait" :disabled="llmLoading || !selectedLlmModelId" class="px-5 py-2 rounded-xl bg-amber-600 text-white text-sm font-black disabled:opacity-50">
              {{ llmLoading ? '生成中...' : '生成画像' }}
            </button>
          </div>
        </div>
        <div v-if="llmError" class="bg-red-50 border border-red-100 text-red-700 px-4 py-3 rounded-2xl text-sm font-medium">{{ llmError }}</div>
        <div v-if="llmPortrait.portrait_description || llmPortrait.mbti_reason" class="space-y-3">
          <div v-if="llmPortrait.portrait_description" class="text-sm text-amber-800 whitespace-pre-wrap leading-relaxed">{{ llmPortrait.portrait_description }}</div>
          <div v-if="llmPortrait.mbti_type" class="flex items-center gap-2 flex-wrap text-sm font-bold text-amber-900">
            <span class="px-3 py-1 rounded-full bg-amber-50 border border-amber-200">MBTI: {{ llmPortrait.mbti_type }}</span>
            <span v-if="llmPortrait.model_name" class="px-3 py-1 rounded-full bg-amber-50 border border-amber-200">模型: {{ llmPortrait.model_name }}</span>
          </div>
          <div v-if="llmPortrait.mbti_reason" class="text-sm text-amber-800 whitespace-pre-wrap leading-relaxed">{{ llmPortrait.mbti_reason }}</div>
        </div>
        <div v-else class="text-sm text-amber-700">选择一个识别模型生成更完整的画像描述与 MBTI 理由。</div>
      </section>

      <section class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="bg-white rounded-2xl border border-amber-100 shadow-sm p-5">
          <div class="text-xs font-black text-amber-700">创作/识别</div>
          <div class="mt-2 text-2xl font-black text-amber-950">{{ emotionData.stats?.total_generations || 0 }} / {{ emotionData.stats?.total_analyses || 0 }}</div>
          <div class="mt-1 text-xs text-amber-600">生成次数 / 识别次数</div>
        </div>
        <div class="bg-white rounded-2xl border border-amber-100 shadow-sm p-5">
          <div class="text-xs font-black text-amber-700">主导标签</div>
          <div class="mt-2 text-lg font-black text-amber-950">{{ emotionData.stats?.dominant_mood_tag || '未知' }}</div>
          <div class="mt-1 text-xs text-amber-600">基于历史识别标签统计</div>
        </div>
        <div class="bg-white rounded-2xl border border-amber-100 shadow-sm p-5">
          <div class="text-xs font-black text-amber-700">常用风格</div>
          <div class="mt-2 text-lg font-black text-amber-950">{{ (emotionData.distributions?.styles?.[0]?.name) || '—' }}</div>
          <div class="mt-1 text-xs text-amber-600">基于作品分类统计</div>
        </div>
        <div class="bg-white rounded-2xl border border-amber-100 shadow-sm p-5">
          <div class="text-xs font-black text-amber-700">最近活跃</div>
          <div class="mt-2 text-sm font-black text-amber-950">{{ emotionData.stats?.last_activity_at ? emotionData.stats.last_activity_at.slice(0, 19).replace('T', ' ') : '—' }}</div>
          <div class="mt-1 text-xs text-amber-600">最后一条记录时间</div>
        </div>
      </section>

      <section class="grid grid-cols-1 md:grid-cols-2 gap-8">
        <section class="bg-white p-8 rounded-3xl border border-amber-100 shadow-lg space-y-6 flex flex-col">
          <h3 class="text-xl font-black text-amber-950 tracking-tight flex items-center gap-2">
            <svg class="w-5 h-5 text-amber-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 3v18h18" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 15l3-3 4 4 6-6" /></svg>
            情绪标签分布
          </h3>
          <div ref="tagBarChartRef" class="w-full h-80 min-h-[320px]"></div>
        </section>

        <section class="bg-white p-8 rounded-3xl border border-amber-100 shadow-lg space-y-6 flex flex-col">
          <h3 class="text-xl font-black text-amber-950 tracking-tight flex items-center gap-2">
            <svg class="w-5 h-5 text-amber-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            标签趋势
          </h3>
          <div ref="timelineChartRef" class="w-full h-80 min-h-[320px]"></div>
        </section>
      </section>

      <section class="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div class="bg-white p-8 rounded-3xl border border-amber-100 shadow-lg space-y-6">
          <h3 class="text-xl font-black text-amber-950 tracking-tight flex items-center gap-2">
            <svg class="w-5 h-5 text-amber-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 3v18h18" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 15l3-3 4 4 6-6" /></svg>
            分布概览
          </h3>
          <div class="space-y-4">
            <div>
              <div class="text-xs font-black text-amber-700">情绪标签</div>
              <div class="mt-2 flex flex-wrap gap-2">
                <button v-for="e in (emotionData.distributions?.mood_tags || [])" :key="e.name" type="button" @click="applyMoodPreset(e.name)" class="px-3 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100">
                  {{ e.name }} · {{ e.count }}
                </button>
              </div>
            </div>
            <div v-if="(emotionData.distributions?.styles || []).length">
              <div class="text-xs font-black text-amber-700">常用风格</div>
              <div class="mt-2 flex flex-wrap gap-2">
                <button v-for="s in emotionData.distributions.styles" :key="s.name" type="button" @click="applyStylePreset(s.name)" class="px-3 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100">
                  {{ s.name }} · {{ s.count }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <div class="bg-white p-8 rounded-3xl border border-amber-100 shadow-lg space-y-6">
          <h3 class="text-xl font-black text-amber-950 tracking-tight flex items-center gap-2">
            <svg class="w-5 h-5 text-amber-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" /></svg>
            最近记录
          </h3>
          <div class="space-y-3">
            <div v-for="(t, idx) in (emotionData.recent_tracks || [])" :key="idx" class="rounded-2xl border border-amber-100 bg-amber-50/40 p-4">
              <div class="flex items-center justify-between gap-3 flex-wrap">
                <div class="text-xs font-bold text-amber-800">
                  {{ t.created_at ? t.created_at.slice(0, 19).replace('T', ' ') : '' }}
                  <span v-if="t.top_mood_tag" class="ml-2 px-2 py-0.5 rounded-full bg-white border border-amber-200 text-amber-800">{{ t.top_mood_tag }}</span>
                </div>
                <div v-if="t.generation_id" class="text-xs font-bold text-amber-700">生成#{{ t.generation_id }}</div>
              </div>
              <div v-if="t.descriptions" class="mt-2 text-xs text-amber-800 break-words">{{ t.descriptions }}</div>
              <audio v-if="t.audio_url" controls preload="none" :src="t.audio_url" class="mt-3 w-full h-8 accent-amber-500"></audio>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../lib/api'
import * as echarts from 'echarts'
import 'echarts-wordcloud'

const router = useRouter()
const me = ref(null)
const emotionData = ref({})
const error = ref('')
const loading = ref(true)
const llmLoading = ref(false)
const llmError = ref('')
const llmModels = ref([])
const selectedLlmModelId = ref('')
const llmPortrait = ref({ portrait_description: '', mbti_type: '', mbti_reason: '', model_name: '' })

const tagBarChartRef = ref(null)
const timelineChartRef = ref(null)

let tagBarChart = null
let timelineChart = null

const applyStylePreset = (style) => {
  const s = String(style || '').trim()
  if (!s) return
  router.push({ path: '/generate', query: { style: s } })
}

const applyMoodPreset = (label) => {
  const l = String(label || '').trim()
  if (!l) return
  router.push({ path: '/generate', query: { descriptions: l, title: `情绪：${l}` } })
}

const initTagBarChart = () => {
  if (!tagBarChartRef.value) return
  if (tagBarChartRef.value.clientHeight === 0) tagBarChartRef.value.style.height = '320px'
  tagBarChart = echarts.init(tagBarChartRef.value)
  const data = (emotionData.value.distributions?.mood_tags || []).slice(0, 12)
  const names = data.map((x) => x.name)
  const counts = data.map((x) => Number(x.count || 0))
  const option = {
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: { type: 'value', axisLabel: { color: '#b45309', fontWeight: 'bold' }, splitLine: { lineStyle: { color: '#fef3c7' } } },
    yAxis: { type: 'category', data: names, axisLabel: { color: '#b45309', fontWeight: 'bold' } },
    series: [
      {
        type: 'bar',
        data: counts,
        itemStyle: { color: '#f59e0b' },
        barWidth: 14
      }
    ]
  }
  tagBarChart.setOption(option)
}

const initTimelineChart = () => {
  if (!timelineChartRef.value) return
  if (timelineChartRef.value.clientHeight === 0) timelineChartRef.value.style.height = '320px'
  timelineChart = echarts.init(timelineChartRef.value)
  const dates = emotionData.value.timeline?.dates || []
  const series = (emotionData.value.timeline?.series || []).map((s) => ({
    name: s.name,
    type: 'line',
    smooth: true,
    data: s.data || [],
    symbolSize: 6
  }))
  const option = {
    tooltip: { trigger: 'axis' },
    legend: { data: (emotionData.value.timeline?.series || []).map((s) => s.name), textStyle: { color: '#92400e', fontWeight: 'bold' } },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: { type: 'category', data: dates, axisLabel: { color: '#b45309', fontWeight: 'bold' }, axisLine: { lineStyle: { color: '#fcd34d' } } },
    yAxis: { type: 'value', axisLabel: { color: '#b45309', fontWeight: 'bold' }, splitLine: { lineStyle: { type: 'dashed', color: '#fef3c7' } } },
    series
  }
  timelineChart.setOption(option)
}

const fetchData = async () => {
  error.value = ''
  loading.value = true
  try {
    const meRes = await api.get('/api/v1/users/me')
    me.value = meRes.data

    const emotionRes = await api.get('/api/v1/profile/emotion_data')
    emotionData.value = emotionRes.data

    const modelsRes = await api.get('/api/v1/public/models?model_type=recognition')
    llmModels.value = modelsRes.data?.models || []
    if (llmModels.value.length > 0 && !selectedLlmModelId.value) {
      const d = llmModels.value.find((m) => m.is_default) || llmModels.value[0]
      selectedLlmModelId.value = d.id
    }

    if (emotionData.value.total_tracks > 0) {
      setTimeout(() => {
        initTagBarChart()
        initTimelineChart()
      }, 100)
    }
  } catch (e) {
    error.value = e.response?.data?.detail || '获取画像数据失败'
  } finally {
    loading.value = false
  }
}

const generateLlmPortrait = async () => {
  llmError.value = ''
  llmLoading.value = true
  try {
    const payload = {}
    if (selectedLlmModelId.value) payload.model_id = Number(selectedLlmModelId.value)
    const res = await api.post('/api/v1/profile/portrait/llm', payload)
    llmPortrait.value = res.data || llmPortrait.value
    if (llmPortrait.value.mbti_type) {
      emotionData.value.mbti = llmPortrait.value.mbti_type
    }
  } catch (e) {
    llmError.value = e.response?.data?.detail || '画像生成失败'
  } finally {
    llmLoading.value = false
  }
}

const handleResize = () => {
  if (tagBarChart) tagBarChart.resize()
  if (timelineChart) timelineChart.resize()
}

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  if (tagBarChart) tagBarChart.dispose()
  if (timelineChart) timelineChart.dispose()
})
</script>
