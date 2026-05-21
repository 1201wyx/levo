<template>
  <div class="space-y-8">
    <header class="space-y-2">
      <h1 class="text-3xl md:text-4xl font-black text-amber-950 tracking-tight">音乐情感识别</h1>
      <p class="text-amber-700 font-medium">上传音频文件，获取情绪标签与描述词</p>
    </header>

    <section class="bg-white/70 backdrop-blur border border-amber-100 rounded-3xl p-6 md:p-8 shadow-sm space-y-6">
      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div class="space-y-2">
          <label class="block text-sm font-semibold text-amber-800">音频文件 (.wav/.mp3/.flac/.ogg)</label>
          <input
            type="file"
            accept=".wav,.mp3,.flac,.ogg,audio/*"
            @change="handleFileChange"
            class="block w-full text-sm text-amber-900 file:mr-4 file:py-2.5 file:px-4 file:rounded-xl file:border-0 file:text-sm file:font-bold file:bg-amber-100 file:text-amber-800 hover:file:bg-amber-200"
          />
        </div>
        <div class="space-y-2">
          <label class="block text-sm font-semibold text-amber-800">识别模型</label>
          <select v-model="selectedModelId" class="block w-full px-4 py-2.5 bg-amber-50 border border-amber-200 text-amber-900 rounded-xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm">
            <option v-if="availableModels.length === 0" value="">加载中...</option>
            <option v-for="m in availableModels" :key="m.id" :value="m.id">
              {{ m.model_name }} {{ m.is_default ? '(默认)' : '' }}
            </option>
          </select>
        </div>
      </div>

      <div class="flex items-center gap-3">
        <button
          @click="analyze"
          :disabled="loading || !selectedFile"
          class="px-6 py-3 rounded-2xl font-black text-white bg-amber-500 hover:bg-amber-600 disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-amber-200"
        >
          {{ loading ? '识别中...' : '开始识别' }}
        </button>
        <button
          v-if="selectedFile"
          @click="togglePlay"
          :disabled="loading"
          class="px-6 py-3 rounded-2xl font-black bg-white text-amber-700 border border-amber-200 hover:bg-amber-50 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {{ isPlaying ? '暂停播放' : '播放音频' }}
        </button>
        <button
          v-if="selectedFile"
          @click="reset"
          :disabled="loading"
          class="px-6 py-3 rounded-2xl font-black bg-white text-amber-700 border border-amber-200 hover:bg-amber-50 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          重置
        </button>
      </div>

      <div v-if="error" class="bg-red-50 border border-red-100 text-red-700 px-4 py-3 rounded-2xl text-sm font-medium">
        {{ error }}
      </div>

      <div v-if="result" class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div v-if="result.qwen_data?.user_summary" class="md:col-span-3 bg-gradient-to-br from-amber-100 to-amber-50 border border-amber-200 rounded-3xl p-6 shadow-sm relative overflow-hidden group">
          <div class="absolute -right-4 -top-4 w-24 h-24 bg-amber-200/50 rounded-full blur-2xl group-hover:scale-150 transition-transform duration-700"></div>
          <h3 class="text-lg font-black text-amber-900 mb-2 flex items-center gap-2">
            <svg class="w-5 h-5 text-amber-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" /></svg>
            LeVo 情感诊断
          </h3>
          <p class="text-amber-800 leading-relaxed font-medium relative z-10">{{ result.qwen_data.user_summary }}</p>
        </div>

        <div class="bg-amber-50 border border-amber-100 rounded-2xl p-5">
          <div class="text-xs font-black uppercase tracking-widest text-amber-500">Emotion (主情绪)</div>
          <div class="mt-2 text-3xl font-black text-amber-950">{{ result.emotion_label }}</div>
        </div>
        <div v-if="result.qwen_data?.descriptions" class="md:col-span-2 bg-amber-50 border border-amber-100 rounded-2xl p-5">
          <div class="text-xs font-black uppercase tracking-widest text-amber-500">Descriptions</div>
          <div class="mt-2 text-sm font-semibold text-amber-950 break-words">{{ result.qwen_data.descriptions }}</div>
        </div>
      </div>

      <div v-if="result?.analysis_id" class="bg-emerald-50 border border-emerald-100 text-emerald-700 px-4 py-3 rounded-2xl text-sm font-medium flex items-center justify-between flex-wrap gap-2">
        <span>识别结果已保存到历史记录（记录ID：{{ result.analysis_id }}）</span>
        <router-link to="/history" class="font-bold text-emerald-700 hover:text-emerald-900 underline underline-offset-4">去查看</router-link>
      </div>

      <div v-if="result" class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div class="rounded-3xl border border-amber-100 bg-white/70 backdrop-blur p-4 md:p-6 flex flex-col items-center">
          <h3 class="text-lg font-black text-amber-900 mb-4 self-start">离散情感雷达图</h3>
          <div ref="radarChartRef" class="w-full h-64 md:h-80"></div>
        </div>
        <div class="rounded-3xl border border-amber-100 bg-white/70 backdrop-blur p-4 md:p-6 flex flex-col items-center">
          <h3 class="text-lg font-black text-amber-900 mb-4 self-start">情绪语义词云</h3>
          <div ref="wordCloudChartRef" class="w-full h-64 md:h-80"></div>
        </div>
      </div>

      <div v-if="result" class="rounded-3xl border border-amber-100 bg-white/70 backdrop-blur p-4 md:p-6 space-y-4">
        <h3 class="text-lg font-black text-amber-900">用户确认（用于训练数据）</h3>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div class="space-y-2">
            <div class="text-sm font-bold text-amber-800">情绪标签（可多选）</div>
            <div class="flex flex-wrap gap-2">
              <label
                v-for="t in moodTagOptions"
                :key="t.key"
                class="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-amber-50 border border-amber-200 text-amber-900 text-xs font-bold cursor-pointer hover:bg-amber-100"
              >
                <input type="checkbox" class="accent-amber-500" :value="t.value" v-model="selectedMoodTags" />
                <span>{{ t.label }}</span>
              </label>
            </div>
          </div>
          <div class="space-y-2">
            <div class="text-sm font-bold text-amber-800">描述词（descriptions）</div>
            <textarea
              v-model="selectedDescriptions"
              rows="3"
              class="w-full px-4 py-3 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm resize-none"
              placeholder="例如：soft, melodic, dreamy, romantic, soothing, gentle"
            ></textarea>
          </div>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div class="space-y-2">
            <div class="text-sm font-bold text-amber-800">是否认可本次识别</div>
            <div class="flex items-center gap-4">
              <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-900">
                <input type="checkbox" v-model="isAccepted" class="accent-amber-500" />
                认可
              </label>
              <button
                @click="submitFeedback"
                :disabled="feedbackSubmitting || !result?.analysis_id"
                class="px-5 py-2.5 rounded-2xl font-black text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {{ feedbackSubmitting ? '提交中...' : '提交反馈' }}
              </button>
              <span v-if="feedbackId" class="text-xs font-bold text-emerald-700">已提交（ID：{{ feedbackId }}）</span>
            </div>
          </div>
          <div class="space-y-2">
            <div class="text-sm font-bold text-amber-800">补充说明（可选）</div>
            <input
              v-model="feedbackNote"
              type="text"
              maxlength="200"
              class="w-full px-4 py-3 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm"
              placeholder="例如：更偏「忧郁」，不要「梦幻」"
            />
          </div>
        </div>
      </div>

      <div class="rounded-3xl border border-amber-100 bg-amber-50/40 overflow-hidden">
        <canvas ref="waveCanvas" class="w-full h-[420px] block"></canvas>
        <audio ref="audioRef" class="hidden" crossorigin="anonymous" :src="audioUrl || null" preload="none" @ended="handleAudioEnded" @error="handleAudioError"></audio>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onBeforeUnmount, watch, nextTick, onMounted } from 'vue'
import { api } from '../lib/api'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import 'echarts-wordcloud'

const selectedFile = ref(null)
const loading = ref(false)
const error = ref('')
const result = ref(null)
const isPlaying = ref(false)
const selectedModelId = ref('')
const availableModels = ref([])
const route = useRoute()

const audioUrl = ref('')
const audioRef = ref(null)
const waveCanvas = ref(null)
const radarChartRef = ref(null)
const wordCloudChartRef = ref(null)

let radarChart = null
let wordCloudChart = null

let audioContext
let analyser
let analyserData
let mediaSource
let animationId
let lastCanvasW = 0
let lastCanvasH = 0

const discrete = computed(() => result.value?.qwen_data?.discrete_emotions || {})
const energy01 = computed(() => {
  const h = Number(discrete.value?.Happy ?? 0)
  const a = Number(discrete.value?.Angry ?? 0)
  const v = (h + a) / 200
  return Math.max(0, Math.min(1, v))
})
const warmth01 = computed(() => {
  const h = Number(discrete.value?.Happy ?? 0)
  const r = Number(discrete.value?.Relaxed ?? 0)
  const s = Number(discrete.value?.Sad ?? 0)
  const a = Number(discrete.value?.Angry ?? 0)
  const v = (h + r - s - a) / 200 + 0.5
  return Math.max(0, Math.min(1, v))
})

const moodTagOptions = computed(() => {
  const raw = result.value?.qwen_data?.mood_tags
  if (!Array.isArray(raw)) return []
  return raw
    .map((x, idx) => {
      if (typeof x === 'string') {
        const t = String(x).trim()
        return t ? { key: `${t}_${idx}`, value: t, label: t } : null
      }
      if (x && typeof x === 'object') {
        const tag = String(x.tag || '').trim()
        const score = x.score
        const scoreText = typeof score === 'number' ? `${Math.round(score)}` : (String(score || '').trim() || '')
        if (!tag) return null
        const label = scoreText ? `${tag} (${scoreText})` : tag
        return { key: `${tag}_${idx}`, value: tag, label }
      }
      return null
    })
    .filter(Boolean)
})

const selectedMoodTags = ref([])
const selectedDescriptions = ref('')
const isAccepted = ref(true)
const feedbackNote = ref('')
const feedbackSubmitting = ref(false)
const feedbackId = ref(null)

const allowedExts = new Set(['.wav', '.mp3', '.flac', '.ogg'])

const guessExtFromMime = (mime) => {
  const m = String(mime || '').toLowerCase()
  if (!m) return ''
  if (m.includes('flac')) return '.flac'
  if (m.includes('mpeg') || m.includes('mp3')) return '.mp3'
  if (m.includes('ogg')) return '.ogg'
  if (m.includes('wav')) return '.wav'
  return ''
}

const absoluteUrl = (url) => {
  const u = String(url || '')
  if (!u) return ''
  if (u.startsWith('http://') || u.startsWith('https://')) return u
  const base = import.meta.env.VITE_API_BASE || ''
  return `${base}${u}`
}

const handleAudioEnded = () => {
  isPlaying.value = false
  stopWaveform()
}

const handleAudioError = () => {
  if (!audioRef.value) return
  error.value = '音频加载/解码失败，请确认文件格式或稍后重试'
  isPlaying.value = false
  stopWaveform()
}

const initCharts = () => {
  if (!result.value?.qwen_data) return

  const qwenData = result.value.qwen_data

  // Init Radar Chart
  if (radarChartRef.value) {
    if (radarChart) radarChart.dispose()
    radarChart = echarts.init(radarChartRef.value)
    
    const de = qwenData.discrete_emotions || {}
    const radarOption = {
      tooltip: { trigger: 'item' },
      radar: {
        indicator: [
          { name: 'Happy (欢快)', max: 100 },
          { name: 'Relaxed (放松)', max: 100 },
          { name: 'Sad (忧郁)', max: 100 },
          { name: 'Angry (愤怒)', max: 100 }
        ],
        splitNumber: 4,
        axisName: { color: '#92400e', fontWeight: 'bold' },
        splitArea: {
          areaStyle: {
            color: ['rgba(251, 191, 36, 0.1)', 'rgba(251, 191, 36, 0.2)', 'rgba(251, 191, 36, 0.4)', 'rgba(251, 191, 36, 0.6)'].reverse()
          }
        },
        axisLine: { lineStyle: { color: '#fcd34d' } },
        splitLine: { lineStyle: { color: '#fcd34d' } }
      },
      series: [{
        type: 'radar',
        data: [{
          value: [de.Happy || 0, de.Relaxed || 0, de.Sad || 0, de.Angry || 0],
          name: '情感浓度',
          itemStyle: { color: '#f59e0b' },
          areaStyle: { color: 'rgba(245, 158, 11, 0.5)' }
        }]
      }]
    }
    radarChart.setOption(radarOption)
  }

  // Init Word Cloud
  if (wordCloudChartRef.value) {
    if (wordCloudChart) wordCloudChart.dispose()
    wordCloudChart = echarts.init(wordCloudChartRef.value)
    
    const keywords = qwenData.dynamic_keywords || qwenData.flow_analysis?.dynamic_keywords || []
    const wcData = keywords.map(kw => ({
      name: kw,
      value: Math.random() * 50 + 50
    }))

    const wcOption = {
      tooltip: { show: true },
      series: [{
        type: 'wordCloud',
        shape: 'circle',
        keepAspect: false,
        left: 'center',
        top: 'center',
        width: '90%',
        height: '90%',
        right: null,
        bottom: null,
        sizeRange: [14, 40],
        rotationRange: [-45, 45],
        rotationStep: 15,
        gridSize: 8,
        drawOutOfBound: false,
        layoutAnimation: true,
        textStyle: {
          fontFamily: 'sans-serif',
          fontWeight: 'bold',
          color: function () {
            return 'rgb(' + [
              Math.round(Math.random() * 160 + 50),
              Math.round(Math.random() * 100 + 50),
              Math.round(Math.random() * 50)
            ].join(',') + ')'
          }
        },
        emphasis: { focus: 'self', textStyle: { textShadowBlur: 10, textShadowColor: '#333' } },
        data: wcData
      }]
    }
    wordCloudChart.setOption(wcOption)
  }
}

const stopWaveform = () => {
  if (animationId) cancelAnimationFrame(animationId)
  animationId = null
}

const resizeCanvas = () => {
  if (!waveCanvas.value) return
  const canvas = waveCanvas.value
  const rect = canvas.getBoundingClientRect()
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  const w = Math.max(1, Math.floor(rect.width * dpr))
  const h = Math.max(1, Math.floor(rect.height * dpr))
  if (w === lastCanvasW && h === lastCanvasH) return
  lastCanvasW = w
  lastCanvasH = h
  canvas.width = w
  canvas.height = h
}

const getBarGradient = (ctx, width) => {
  const g = ctx.createLinearGradient(0, 0, width, 0)
  if (warmth01.value >= 0.5) {
    g.addColorStop(0, '#fb7185')
    g.addColorStop(1, '#fbbf24')
    return g
  }
  g.addColorStop(0, '#2563eb')
  g.addColorStop(1, '#a855f7')
  return g
}

const renderWaveform = () => {
  if (!waveCanvas.value || !analyser || !analyserData) return
  resizeCanvas()

  const canvas = waveCanvas.value
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  analyser.getByteFrequencyData(analyserData)

  const w = canvas.width
  const h = canvas.height
  ctx.clearRect(0, 0, w, h)

  const barCount = 72
  const stride = Math.max(1, Math.floor(analyserData.length / barCount))
  const gap = Math.max(2, Math.floor(w * 0.0025))
  const barW = Math.max(2, Math.floor((w - gap * (barCount - 1)) / barCount))
  const base = 0.08 + energy01.value * 0.22
  const boost = 0.55 + energy01.value * 1.15

  ctx.fillStyle = getBarGradient(ctx, w)

  for (let i = 0; i < barCount; i++) {
    const idx = i * stride
    const v = analyserData[idx] / 255
    const mag = Math.min(1, base + v * boost)
    const bh = Math.max(2, Math.floor(mag * h))
    const x = i * (barW + gap)
    const y = h - bh
    ctx.fillRect(x, y, barW, bh)
  }

  animationId = requestAnimationFrame(renderWaveform)
}

const startWaveform = () => {
  stopWaveform()
  animationId = requestAnimationFrame(renderWaveform)
}

const handleFileChange = (event) => {
  error.value = ''
  result.value = null
  const file = event.target?.files?.[0] || null
  if (!file) {
    selectedFile.value = null
    return
  }

  const name = String(file.name || '').toLowerCase()
  const dot = name.lastIndexOf('.')
  const ext = dot >= 0 ? name.slice(dot) : ''
  const mimeExt = guessExtFromMime(file.type)
  const effectiveExt = allowedExts.has(ext) ? ext : (allowedExts.has(mimeExt) ? mimeExt : '')
  if (!effectiveExt) {
    selectedFile.value = null
    error.value = '仅支持上传 .wav/.mp3/.flac/.ogg 格式音频'
    return
  }

  selectedFile.value = file
  if (audioUrl.value) {
    URL.revokeObjectURL(audioUrl.value)
    audioUrl.value = ''
  }
  if (file) {
    audioUrl.value = URL.createObjectURL(file)
    if (audioRef.value) audioRef.value.load()
    stopWaveform()
    isPlaying.value = false
  }
}

const reset = () => {
  selectedFile.value = null
  loading.value = false
  error.value = ''
  result.value = null
  stopWaveform()
  if (audioRef.value) audioRef.value.pause()
  isPlaying.value = false
  if (audioUrl.value) {
    URL.revokeObjectURL(audioUrl.value)
    audioUrl.value = ''
  }
}

const preloadFromQuery = async () => {
  const qAudio = String(route.query.audio_url || '').trim()
  const auto = String(route.query.auto || '') === '1'
  if (!qAudio) return

  error.value = ''
  result.value = null

  try {
    const resp = await fetch(absoluteUrl(qAudio))
    if (!resp.ok) {
      error.value = `历史音频预加载失败（${resp.status}）`
      selectedFile.value = null
      return
    }
    const blob = await resp.blob()
    const qTitle = String(route.query.title || '').trim()
    const pathPart = qAudio.split('?')[0]
    const dot = pathPart.lastIndexOf('.')
    const extFromPath = dot >= 0 ? pathPart.slice(dot).toLowerCase() : ''
    const extFromMime = guessExtFromMime(blob.type)
    const finalExt = allowedExts.has(extFromPath) ? extFromPath : (allowedExts.has(extFromMime) ? extFromMime : '.wav')
    const guessedName = (qTitle || `history_${Date.now()}`) + finalExt
    const file = new File([blob], guessedName, { type: blob.type || 'audio/wav' })

    selectedFile.value = file
    if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
    audioUrl.value = URL.createObjectURL(file)
    if (audioRef.value) audioRef.value.load()
    stopWaveform()
    isPlaying.value = false

    if (auto) {
      await analyze()
    }
  } catch (e) {
    console.error('Failed to preload history audio:', e)
    error.value = '历史音频预加载失败，请检查后端静态文件服务是否可用'
    selectedFile.value = null
  }
}

onMounted(async () => {
  try {
    const res = await api.get('/api/v1/public/models?model_type=recognition')
    availableModels.value = res.data.models || []
    if (availableModels.value.length > 0) {
      const defaultModel = availableModels.value.find(m => m.is_default)
      selectedModelId.value = defaultModel ? defaultModel.id : availableModels.value[0].id
    }
  } catch (e) {
    console.error('Failed to load models:', e)
  }

  await preloadFromQuery()
  window.addEventListener('resize', handleResize)
})

watch(
  () => String(route.query.audio_url || ''),
  async (next, prev) => {
    if (String(next || '').trim() === String(prev || '').trim()) return
    await preloadFromQuery()
  }
)

const handleResize = () => {
  if (radarChart) radarChart.resize()
  if (wordCloudChart) wordCloudChart.resize()
}

const analyze = async () => {
  if (!selectedFile.value) return
  loading.value = true
  error.value = ''
  result.value = null
  feedbackId.value = null
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    if (selectedModelId.value) {
      formData.append('model_id', selectedModelId.value)
    }
    const res = await api.post('/api/v1/emotion/analyze', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    if (res.data?.code !== 200) {
      throw new Error(res.data?.detail || '识别失败')
    }
    result.value = res.data.data
    const q = result.value?.qwen_data || {}
    selectedMoodTags.value = []
    if (Array.isArray(q.mood_tags)) {
      const tags = q.mood_tags
        .map((x) => (typeof x === 'string' ? String(x).trim() : String(x?.tag || '').trim()))
        .filter(Boolean)
      selectedMoodTags.value = Array.from(new Set(tags.slice(0, 3)))
    }
    selectedDescriptions.value = String(q.descriptions || '').trim()
    isAccepted.value = true
    feedbackNote.value = ''
    
    // 等待 DOM 更新后初始化 ECharts
    await nextTick()
    initCharts()

    if (result.value?.audio_url) {
      if (audioUrl.value && audioUrl.value.startsWith('blob:')) {
        try {
          URL.revokeObjectURL(audioUrl.value)
        } catch (e) {
        }
      }
      audioUrl.value = absoluteUrl(result.value.audio_url)
      if (audioRef.value) audioRef.value.load()
      stopWaveform()
      isPlaying.value = false
    }

    await ensureAudio()
    if (!isPlaying.value) {
      try {
        await playAudio()
      } catch (err) {
        const name = String(err?.name || '')
        const msg = String(err?.message || '')
        if (name === 'NotAllowedError' || msg.includes('NotAllowedError') || msg.includes('play()')) {
          isPlaying.value = false
        } else {
          throw err
        }
      }
    }
  } catch (e) {
    error.value = e.response?.data?.detail || e.message || '识别失败'
  } finally {
    loading.value = false
  }
}

const ensureAudio = async () => {
  if (!audioRef.value) await nextTick()
  if (!audioRef.value) return
  if (!audioContext) {
    audioContext = new (window.AudioContext || window.webkitAudioContext)()
    analyser = audioContext.createAnalyser()
    analyser.fftSize = 1024
    analyser.smoothingTimeConstant = 0.85
    analyserData = new Uint8Array(analyser.frequencyBinCount)
    mediaSource = audioContext.createMediaElementSource(audioRef.value)
    mediaSource.connect(analyser)
    analyser.connect(audioContext.destination)
  }
}

const playAudio = async () => {
  if (!audioRef.value) return
  if (!audioUrl.value) return
  await ensureAudio()
  await audioContext?.resume?.()
  await audioRef.value.play()
  isPlaying.value = true
  startWaveform()
}

const pauseAudio = () => {
  if (!audioRef.value) return
  audioRef.value.pause()
  isPlaying.value = false
  stopWaveform()
}

const togglePlay = async () => {
  if (!selectedFile.value) return
  if (isPlaying.value) {
    pauseAudio()
    return
  }
  try {
    await playAudio()
  } catch (e) {
    error.value = e?.message || '播放失败'
  }
}

watch([energy01, warmth01], () => {
  if (isPlaying.value) startWaveform()
})

const submitFeedback = async () => {
  if (!result.value?.analysis_id) return
  feedbackSubmitting.value = true
  try {
    const payload = {
      analysis_id: Number(result.value.analysis_id),
      is_accepted: Boolean(isAccepted.value),
      selected_mood_tags: selectedMoodTags.value,
      selected_descriptions: String(selectedDescriptions.value || '').trim() || null,
      note: String(feedbackNote.value || '').trim() || null
    }
    const res = await api.post('/api/v1/emotion/feedback', payload)
    feedbackId.value = res.data?.data?.feedback_id ?? null
  } catch (e) {
    error.value = e.response?.data?.detail || e.message || '反馈提交失败'
  } finally {
    feedbackSubmitting.value = false
  }
}

onBeforeUnmount(() => {
  stopWaveform()
  if (audioRef.value) audioRef.value.pause()
  if (mediaSource) mediaSource.disconnect()
  if (analyser) analyser.disconnect()
  if (audioContext) audioContext.close()
  audioContext = undefined
  mediaSource = undefined
  analyser = undefined
  analyserData = undefined
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value)
  window.removeEventListener('resize', handleResize)
  if (radarChart) radarChart.dispose()
  if (wordCloudChart) wordCloudChart.dispose()
})
</script>
