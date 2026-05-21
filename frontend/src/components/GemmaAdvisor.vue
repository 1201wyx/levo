<template>
  <div class="bg-white border border-amber-100 rounded-2xl p-5 shadow-sm">
    <div class="flex items-start justify-between gap-3">
      <div>
        <div class="text-sm font-black text-amber-950">Gemma 建议</div>
        <div class="text-xs text-amber-700 mt-1">像聊天一样提问，获取创作建议与提示词改写</div>
      </div>
      <div class="flex items-center gap-2">
        <select
          v-if="sessions.length > 0"
          v-model="activeSessionId"
          @change="handleSwitchSession"
          class="max-w-[160px] px-2.5 py-1 rounded-full text-xs font-bold bg-white text-amber-800 border border-amber-200"
        >
          <option v-for="s in sessions" :key="s.id" :value="s.id">
            {{ s.title }}
          </option>
        </select>
        <div v-if="style" class="px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200">
          {{ style }}
        </div>
        <div class="px-2.5 py-1 rounded-full text-xs font-bold border" :class="statusPillClass">
          {{ statusText }}
        </div>
      </div>
    </div>

    <div class="mt-4 rounded-2xl border border-amber-100 bg-white p-4">
      <div v-if="hasToken" class="flex items-center gap-2 flex-wrap">
        <button @click="createSession" class="px-3 py-2 rounded-xl bg-white border border-amber-200 text-amber-800 text-xs font-black hover:bg-amber-50">
          新对话
        </button>
        <button @click="renameSession" :disabled="!activeSessionId" class="px-3 py-2 rounded-xl bg-white border border-amber-200 text-amber-800 text-xs font-black hover:bg-amber-50 disabled:opacity-50">
          重命名
        </button>
        <button @click="clearSession" :disabled="!activeSessionId" class="px-3 py-2 rounded-xl bg-white border border-amber-200 text-amber-800 text-xs font-black hover:bg-amber-50 disabled:opacity-50">
          清空
        </button>
        <button @click="deleteSession" :disabled="!activeSessionId || activeSessionId === 'default'" class="px-3 py-2 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-black hover:bg-red-100 disabled:opacity-50">
          删除
        </button>
      </div>

      <div class="mt-3 flex items-center gap-2">
        <div class="text-xs font-black text-amber-900">输出模式</div>
        <select v-model="outputMode" class="px-3 py-2 rounded-xl bg-white border border-amber-200 text-amber-800 text-xs font-black">
          <option value="text">对话（纯文本歌词）</option>
          <option value="song_json">歌曲 JSON（可直接应用）</option>
        </select>
      </div>

      <div class="max-h-[320px] overflow-auto space-y-3 pr-1">
        <div v-for="(m, idx) in messages" :key="idx" class="flex" :class="m.role === 'user' ? 'justify-end' : 'justify-start'">
          <div class="max-w-[85%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap"
            :class="m.role === 'user' ? 'bg-amber-600 text-white' : 'bg-amber-50 text-amber-900 border border-amber-100'">
            {{ m.content }}
          </div>
        </div>
      </div>

      <div v-if="statusText !== '已连接'" class="mt-4 rounded-2xl border border-amber-100 bg-amber-50 px-4 py-3">
        <div class="text-xs font-black text-amber-900">连接提示</div>
        <div class="mt-2 text-xs text-amber-800 whitespace-pre-wrap">{{ statusHint }}</div>
      </div>

      <div v-if="suggestedPrompt" class="mt-4 rounded-2xl border border-amber-100 bg-amber-50 px-4 py-3">
        <div class="text-xs font-black text-amber-900">推荐歌词</div>
        <div class="mt-2 text-sm text-amber-800 whitespace-pre-wrap">{{ suggestedPrompt }}</div>
        <div v-if="suggestedDescriptions" class="mt-3 rounded-xl bg-white/70 border border-amber-200 px-3 py-2">
          <div class="text-[11px] font-black text-amber-900">描述词（descriptions）</div>
          <div class="mt-1 text-xs text-amber-800 whitespace-pre-wrap">{{ suggestedDescriptions }}</div>
        </div>
        <div class="mt-3 flex gap-3">
          <button
            v-if="showApply"
            @click="$emit('applyPrompt', { lyrics: suggestedPrompt, descriptions: suggestedDescriptions, auto_prompt_audio_type: suggestedAutoType })"
            class="px-4 py-2 rounded-xl bg-white border border-amber-200 text-amber-800 text-xs font-black hover:bg-amber-50"
          >
            应用到创作
          </button>
        </div>
      </div>

      <div v-if="songJsonText" class="mt-4 rounded-2xl border border-amber-100 bg-white px-4 py-3">
        <div class="text-xs font-black text-amber-900">歌曲 JSON</div>
        <div class="mt-2 text-xs text-amber-800 whitespace-pre-wrap">{{ songJsonText }}</div>
      </div>

      <div class="mt-4 flex gap-3">
        <textarea
          v-model="input"
          rows="2"
          class="flex-1 rounded-2xl border border-amber-200 bg-amber-50/50 px-4 py-3 text-sm text-amber-900 focus:outline-none focus:ring-2 focus:ring-amber-300 resize-none"
          :placeholder="placeholder"
          @keydown.enter.exact.prevent="ask"
        />
        <button
          @click="ask"
          :disabled="loading || !input.trim()"
          class="w-24 rounded-2xl bg-amber-600 text-white text-xs font-black disabled:opacity-50"
        >
          {{ loading ? '...' : '发送' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../lib/api'

const props = defineProps({
  style: { type: String, default: '' },
  placeholder: { type: String, default: '例如：请生成 LeVo JSONL gt_lyric 规范歌词（分号分隔）：[intro-medium]; [verse]...; [pre-chorus]...; [chorus]...; [bridge]...; [final-chorus]...; [outro-medium]。输出中文短句，不要解释、不要markdown。' },
  showApply: { type: Boolean, default: false },
  initialMessage: { type: String, default: '' }
})

defineEmits(['applyPrompt'])

const input = ref(props.initialMessage || '')
const loading = ref(false)
const messages = ref([])
const suggestedPrompt = ref('')
const suggestedDescriptions = ref('')
const suggestedAutoType = ref('')
const outputMode = ref('text')
const songJsonText = ref('')
const status = ref({ configured: false, reachable: false, base_url: '', model: '' })
const statusLoadError = ref(false)
const lastSend = ref({ text: '', at: 0 })
const sessions = ref([])
const activeSessionId = ref(localStorage.getItem('gemma_session_id') || 'default')

const hasToken = computed(() => Boolean(localStorage.getItem('token')))

const resetLocalMessages = () => {
  messages.value = [
    { role: 'assistant', content: '你可以问：生成篮球比赛“竞技场摇滚”歌词。输出 4 段纯文本歌词（段落间空行），我会在后端自动套入 LeVo 结构标签并返回可直接用于生成的提示词。' }
  ]
}
resetLocalMessages()

watch(
  () => props.initialMessage,
  (v) => {
    if (!input.value.trim() && v) input.value = v
  }
)

const statusText = computed(() => {
  if (statusLoadError.value) return '后端离线'
  if (!status.value.configured) return '未配置'
  if (!status.value.reachable) return '未连接'
  return '已连接'
})

const statusPillClass = computed(() => {
  if (statusLoadError.value) return 'bg-slate-50 text-slate-700 border-slate-200'
  if (!status.value.configured) return 'bg-slate-50 text-slate-700 border-slate-200'
  if (!status.value.reachable) return 'bg-amber-50 text-amber-800 border-amber-200'
  return 'bg-emerald-50 text-emerald-700 border-emerald-200'
})

const statusHint = computed(() => {
  if (statusLoadError.value) {
    return '无法获取后端状态（可能后端刚重启/网络断开/端口未启动）。\n请确认后端已启动：http://127.0.0.1:8000/docs'
  }
  if (!status.value.configured) {
    return '后端未读取到 LLM_BASE_URL/LLM_MODEL。\n请检查 backend/.env，并重启后端。'
  }
  if (!status.value.reachable) {
    return `后端已读取配置，但无法访问模型服务。\nbase_url: ${status.value.base_url}\nmodel: ${status.value.model}\n如果模型在服务器 Ollama 上：请先在本地开启 SSH 转发（示例）\nssh -p 33651 -L 11434:127.0.0.1:11434 root@connect.nmb2.seetacloud.com`
  }
  return ''
})

const refreshStatus = async () => {
  try {
    const res = await api.get('/api/v1/agent/status')
    if (res.data) status.value = res.data
    statusLoadError.value = false
  } catch (e) {
    statusLoadError.value = true
    status.value = { ...status.value, reachable: false }
  }
}

onMounted(() => {
  refreshStatus()
  if (hasToken.value) {
    refreshSessions()
  }
})

const refreshSessions = async () => {
  try {
    const res = await api.get('/api/v1/agent/sessions')
    sessions.value = res.data?.items || []
    if (!sessions.value.find((s) => s.id === activeSessionId.value)) {
      activeSessionId.value = sessions.value[0]?.id || 'default'
    }
    localStorage.setItem('gemma_session_id', activeSessionId.value)
    await loadHistory(activeSessionId.value)
  } catch (e) {
    sessions.value = []
    resetLocalMessages()
  }
}

const refreshSessionsMeta = async () => {
  try {
    const res = await api.get('/api/v1/agent/sessions')
    sessions.value = res.data?.items || []
    if (!sessions.value.find((s) => s.id === activeSessionId.value)) {
      activeSessionId.value = sessions.value[0]?.id || 'default'
      localStorage.setItem('gemma_session_id', activeSessionId.value)
    }
  } catch (e) {}
}

const loadHistory = async (sessionId) => {
  if (!hasToken.value) return
  try {
    const res = await api.get('/api/v1/agent/history', { params: { limit: 200, session_id: sessionId || 'default' } })
    const items = res.data?.items || []
    if (items.length > 0) {
      messages.value = items.map((i) => ({ role: i.role, content: i.content }))
      return
    }
    resetLocalMessages()
  } catch (e) {
    resetLocalMessages()
  }
}

const handleSwitchSession = async () => {
  localStorage.setItem('gemma_session_id', activeSessionId.value || 'default')
  await loadHistory(activeSessionId.value || 'default')
}

const createSession = async () => {
  if (!hasToken.value) return
  try {
    const res = await api.post('/api/v1/agent/sessions', { title: '新对话' })
    const sid = res.data?.id
    await refreshSessions()
    if (sid) {
      activeSessionId.value = sid
      localStorage.setItem('gemma_session_id', sid)
      await loadHistory(sid)
    }
  } catch (e) {}
}

const renameSession = async () => {
  if (!hasToken.value) return
  const sid = activeSessionId.value || 'default'
  const cur = sessions.value.find((s) => s.id === sid)?.title || '对话'
  const next = window.prompt('请输入对话名称（最多120字符）', cur)
  if (next === null) return
  const title = String(next).trim()
  if (!title) return
  try {
    await api.patch(`/api/v1/agent/sessions/${sid}`, { title })
    await refreshSessions()
  } catch (e) {}
}

const clearSession = async () => {
  if (!hasToken.value) return
  const sid = activeSessionId.value || 'default'
  const ok = window.confirm('确认清空当前对话记录吗？')
  if (!ok) return
  try {
    await api.post('/api/v1/agent/history/clear', null, { params: { session_id: sid } })
    resetLocalMessages()
  } catch (e) {}
}

const deleteSession = async () => {
  if (!hasToken.value) return
  const sid = activeSessionId.value
  if (!sid || sid === 'default') return
  const ok = window.confirm('确认删除当前对话吗？删除后无法恢复。')
  if (!ok) return
  try {
    await api.delete(`/api/v1/agent/sessions/${sid}`)
    activeSessionId.value = 'default'
    localStorage.setItem('gemma_session_id', 'default')
    await refreshSessions()
  } catch (e) {}
}

const ask = async () => {
  if (loading.value) return
  const text = input.value.trim()
  if (!text) return
  const now = Date.now()
  if (text === lastSend.value.text && now - lastSend.value.at < 800) return
  lastSend.value = { text, at: now }
  input.value = ''
  loading.value = true
  suggestedPrompt.value = ''
  suggestedDescriptions.value = ''
  suggestedAutoType.value = ''
  songJsonText.value = ''
  messages.value.push({ role: 'user', content: text })
  try {
    const history = messages.value.slice(-10).map((m) => ({ role: m.role, content: m.content }))
    const res = await api.post('/api/v1/agent/chat', { message: text, messages: history, style: props.style || null, session_id: activeSessionId.value || 'default', output_mode: outputMode.value })
    const data = res.data || {}
    if (data.reply) {
      messages.value.push({ role: 'assistant', content: data.reply })
    }
    suggestedPrompt.value = data.suggested_prompt || ''
    suggestedDescriptions.value = data.suggested_descriptions || ''
    suggestedAutoType.value = data.suggested_auto_prompt_audio_type || data.selected_style || props.style || ''
    if (data.song_json) {
      try {
        songJsonText.value = JSON.stringify(data.song_json, null, 2)
      } catch (e) {
        songJsonText.value = String(data.song_json)
      }
      messages.value.push({ role: 'assistant', content: `SONG_JSON:\n${songJsonText.value}` })
    }
  } catch (e) {
    messages.value.push({ role: 'assistant', content: '请求失败，请检查后端与模型连通性。' })
  } finally {
    loading.value = false
    refreshStatus()
    if (hasToken.value) refreshSessionsMeta()
  }
}
</script>
