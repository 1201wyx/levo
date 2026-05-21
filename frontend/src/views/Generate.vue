<template>
  <div class="w-full min-h-screen px-4 sm:px-6 lg:px-10 space-y-10 pb-24 text-amber-900">
    <header class="text-center space-y-4">
      <h2 class="text-4xl md:text-5xl font-black text-amber-950 tracking-tight">
        创作您的专属 <span class="bg-gradient-to-r from-amber-500 to-orange-600 bg-clip-text text-transparent">情感曲目</span>
      </h2>
      <p class="text-amber-700 text-lg italic font-medium">输入结构化歌词与风格条件，让 LeVo 更稳定地生成目标音乐。</p>
    </header>

    <div class="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
      <section class="space-y-6 lg:col-span-7">
        <div class="bg-white p-8 rounded-3xl border border-amber-100 shadow-xl hover:border-amber-300 transition-all group">
          <div class="space-y-6">
            <div v-if="notice.message" :class="noticeClass" class="px-4 py-3 rounded-xl text-sm font-bold">
              {{ notice.message }}
            </div>

            <div>
              <label class="block text-sm font-bold text-amber-800 mb-3 tracking-widest uppercase">歌词输入 (Lyrics)</label>
              <textarea 
                v-model="prompt"
                rows="8" 
                class="w-full px-6 py-4 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all resize-none text-lg leading-relaxed placeholder-amber-300"
                placeholder="[intro-medium]; [verse] 夜色像鼓点敲在胸口. 电吉他划破沉默的风. 我们在战术里奔跑.; [pre-chorus] 时间绷到极限. 呼吸贴着防守.; [chorus] 燃烧吧硬木上的火焰! 我们要把胜利唱到天亮!; [bridge] 暂停的深呼吸. 抬头看那道光.; [final-chorus] 更猛烈的呐喊. 最后一击定胜负.; [outro-medium]"
              ></textarea>
              <div class="mt-2 flex flex-wrap items-center gap-2">
                <button @click="fillBasketballTemplate" type="button" class="px-3 py-1.5 rounded-xl text-xs font-black bg-amber-100 text-amber-800 hover:bg-amber-200 border border-amber-200">
                  篮球赛场模板
                </button>
                <button @click="prompt=''" type="button" class="px-3 py-1.5 rounded-xl text-xs font-black bg-white text-amber-700 hover:bg-amber-50 border border-amber-200">
                  清空歌词
                </button>
                <span class="text-xs text-amber-700">推荐使用 LeVo 结构串（分号分隔）。必须包含 [verse] 和 [chorus]，不要 Markdown。</span>
              </div>
            </div>

            <div>
              <label class="block text-xs font-bold text-amber-800 tracking-widest uppercase mb-2">作品名称 (Title)</label>
              <input
                v-model="songTitle"
                type="text"
                maxlength="120"
                class="w-full px-5 py-3 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm"
                placeholder="例如：雨夜心事（可选）"
              />
            </div>
            
            <div class="grid grid-cols-2 gap-6">
              <div>
                <label class="block text-xs font-bold text-amber-800 tracking-widest uppercase mb-2">预设流派 (auto_prompt_audio_type)</label>
                <select v-model="style" :disabled="!!promptAudioFile" class="w-full px-5 py-3 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm disabled:opacity-60">
                  <option v-for="o in STYLE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
                </select>
                <p class="mt-2 text-xs text-amber-700">
                  {{ currentStyleOption.description }}
                  <span v-if="promptAudioFile" class="ml-2 font-bold text-amber-800">已上传参考音频，将优先使用参考音频而非预设流派。</span>
                </p>
              </div>
              <div>
                <label class="block text-xs font-bold text-amber-800 tracking-widest uppercase mb-2">生成模型 (Model)</label>
                <select v-model="selectedModelId" class="w-full px-5 py-3 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm">
                  <option v-if="availableModels.length === 0" value="">加载中...</option>
                  <option v-for="m in availableModels" :key="m.id" :value="m.id">
                    {{ m.model_name }} {{ m.is_default ? '(默认)' : '' }}
                  </option>
                </select>
              </div>
            </div>

            <div>
              <label class="block text-xs font-bold text-amber-800 tracking-widest uppercase mb-2">描述词 (descriptions，可选)</label>
              <textarea
                v-model="descriptions"
                rows="2"
                class="w-full px-5 py-3 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm resize-none"
                placeholder="例如：竞技场摇滚, 体育颂歌, 140bpm, 失真电吉他, 强劲鼓组, 贝斯推进, 万人合唱"
              ></textarea>
              <p class="mt-2 text-xs text-amber-700">用于补充配器/情绪/节奏关键词，建议逗号分隔，避免写说明书。</p>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <label class="block text-xs font-bold text-amber-800 tracking-widest uppercase mb-2">参考音频 (prompt_audio_path)</label>
                <input
                  type="file"
                  accept=".wav,.mp3,.flac,.ogg,audio/*"
                  @change="handlePromptAudioFileChange"
                  class="block w-full text-sm text-amber-900 file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-bold file:bg-amber-100 file:text-amber-800 hover:file:bg-amber-200"
                />
                <p class="mt-2 text-xs text-amber-700">可上传参考音频引导旋律/音色（支持 wav/mp3/flac/ogg）。</p>
              </div>
              <div>
                <label class="block text-xs font-bold text-amber-800 tracking-widest uppercase mb-2">生成类型 (generate_type)</label>
                <select v-model="generateType" class="w-full px-5 py-3 bg-amber-50/50 border border-amber-200 text-amber-900 rounded-2xl focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all text-sm">
                  <option value="mixed">混合（人声+伴奏）</option>
                  <option value="vocal">仅人声（vocal）</option>
                  <option value="bgm">仅伴奏（bgm）</option>
                  <option value="separate">分离输出（separate）</option>
                </select>
                <p class="mt-2 text-xs text-amber-700">用于控制输出音轨类型，分离模式可用于可视化联动。</p>
              </div>
              <div class="space-y-3">
                <label class="block text-xs font-bold text-amber-800 tracking-widest uppercase">摇滚微调模式</label>
                <div class="rounded-2xl border border-amber-200 bg-amber-50/50 px-4 py-3">
                  <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-900">
                    <input type="checkbox" v-model="rockUseLora" :disabled="!isRockStyle" class="accent-amber-500" />
                    摇滚启用 LoRA 微调
                  </label>
                  <p class="mt-2 text-xs text-amber-700">勾选：Rock+LoRA；不勾选：Rock 基础模型（仅摇滚风格生效）。</p>
                </div>
                <div class="rounded-2xl border border-amber-200 bg-amber-50/50 px-4 py-3">
                  <div class="flex items-center justify-between">
                    <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-900">
                      <input type="checkbox" v-model="useFlashAttn" class="accent-amber-500" />
                      使用 Flash Attention
                    </label>
                    <label class="inline-flex items-center gap-2 text-sm font-semibold text-amber-900">
                      <input type="checkbox" v-model="lowMem" class="accent-amber-500" />
                      低显存模式
                    </label>
                  </div>
                  <p class="mt-2 text-xs text-amber-700">用于推理性能/显存兼容性，若环境不支持可关闭 Flash Attention。</p>
                </div>
              </div>
            </div>

            <button 
              @click="handleGenerate"
              :disabled="isGenerating || !prompt"
              class="w-full py-5 bg-amber-500 hover:bg-amber-600 text-white rounded-2xl font-black text-xl shadow-lg shadow-amber-200 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed group"
            >
              <span v-if="isGenerating" class="flex items-center justify-center">
                <svg class="animate-spin -ml-1 mr-3 h-6 w-6 text-white" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
                正在为您谱写中...
              </span>
              <span v-else class="flex items-center justify-center">
                <svg class="mr-2 w-6 h-6 group-hover:rotate-12 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z" /></svg>
                开始情感创作
              </span>
            </button>
          </div>
        </div>

      </section>

      <section class="space-y-6 lg:col-span-5">
        <div class="lg:sticky lg:top-6 space-y-6">
          <GemmaAdvisor
            :style="currentStyleOption.label"
            :show-apply="true"
            :initial-message="advisorInitMessage"
            @applyPrompt="applySuggestedPrompt"
          />
          <div class="bg-white/60 rounded-3xl border border-amber-100 shadow-sm overflow-hidden">
            <div class="p-6 border-b border-amber-100 bg-amber-50/40">
              <div class="text-sm font-black text-amber-950">创作成果</div>
              <div class="text-xs text-amber-700 mt-1">生成完成后会在这里展示音频，可直接播放与跳转识别</div>
            </div>
            <div class="p-6">
              <div v-if="!currentTaskId && !isGenerating && !results.length" class="py-10 text-center">
                <div class="w-16 h-16 bg-amber-100 rounded-full flex items-center justify-center mx-auto">
                  <svg class="w-8 h-8 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19V6l12-3v13M9 19c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zm12-3c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zM9 10l12-3" /></svg>
                </div>
                <p class="mt-4 text-xs font-black uppercase tracking-widest text-amber-700">暂无结果</p>
                <p class="mt-2 text-sm text-amber-600 font-medium">点击“开始情感创作”后等待生成完成</p>
              </div>
              <div v-else-if="isGenerating" class="space-y-6">
                <div class="flex items-center gap-4">
                  <div class="relative w-14 h-14">
                    <div class="absolute inset-0 border-4 border-amber-500/20 rounded-full"></div>
                    <div class="absolute inset-0 border-4 border-t-amber-500 rounded-full animate-spin"></div>
                  </div>
                  <div class="flex-1 min-w-0">
                    <div class="text-lg font-black text-amber-900 truncate">{{ statusText }}</div>
                    <div class="text-xs font-bold text-amber-600 tracking-widest uppercase mt-1">超时倒计时 {{ remainText }}</div>
                  </div>
                </div>
                <div class="w-full bg-amber-100 h-2 rounded-full overflow-hidden">
                  <div class="bg-amber-500 h-full animate-pulse transition-all" :style="{width: progress + '%'}"></div>
                </div>
                <button @click="cancelGenerate" class="w-full px-4 py-3 rounded-2xl text-sm font-black text-white bg-red-600 hover:bg-red-700 transition-all">
                  取消本次生成
                </button>
              </div>
              <div v-else-if="results.length" class="space-y-4">
                <div v-for="res in results" :key="res.id" class="bg-white p-5 rounded-2xl border border-amber-200 hover:border-amber-400 transition-all flex flex-col gap-4 shadow-sm">
                  <div class="flex items-center justify-between gap-3">
                    <span class="text-xs font-black uppercase tracking-widest text-amber-600">{{ res.track_type }}</span>
                    <div class="flex items-center gap-3">
                      <a
                        v-if="res.file_url"
                        :href="absoluteUrl(res.file_url)"
                        :download="downloadName(res.file_url)"
                        class="text-xs font-bold text-amber-600 hover:text-amber-800 flex items-center gap-1 transition-colors"
                      >
                        下载到本地
                      </a>
                      <button v-if="res.generation_id" @click="downloadWorkPackage(res)" class="text-xs font-bold text-amber-600 hover:text-amber-800 flex items-center gap-1 transition-colors">
                        作品包
                      </button>
                      <button v-if="res.file_url" @click="goEmotionAnalyze(res)" class="text-xs font-bold text-amber-600 hover:text-amber-800 flex items-center gap-1 transition-colors">
                        <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /></svg>
                        识别情感
                      </button>
                    </div>
                  </div>
                  <audio controls preload="none" :src="absoluteUrl(res.file_url)" class="w-full h-8 accent-amber-500"></audio>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, reactive, ref, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../lib/api'
import GemmaAdvisor from '../components/GemmaAdvisor.vue'

const GENERATE_TIMEOUT_MS = 600000
const REMOTE_CANCEL_BASE = import.meta.env.VITE_REMOTE_CANCEL_BASE || 'http://127.0.0.1:6006/cancel_music'
const REMOTE_GENERATE_STATE_KEY = 'remote_generate_state_v1'
const base = computed(() => import.meta.env.VITE_API_BASE ?? '')
const route = useRoute()
const router = useRouter()
const ALLOWED_AUDIO_EXTS = new Set(['.wav', '.mp3', '.flac', '.ogg'])
const STYLE_OPTIONS = [
  { value: 'Auto', label: '自动（Auto）', autoPromptType: 'Auto', description: '自动选择提示音色与基底风格，适合不确定方向时使用。' },
  { value: 'Pop', label: '流行（Pop）', autoPromptType: 'Pop', description: '温暖旋律、主歌副歌清晰，适合叙事抒情。' },
  { value: 'Latin', label: '拉丁（Latin）', autoPromptType: 'Latin', description: '律动鲜明、打击感更强，适合热情舞曲氛围。' },
  { value: 'Rock', label: '摇滚（Rock）', autoPromptType: 'Rock', description: '鼓与电吉他驱动，冲击感与推进感更强。' },
  { value: 'Metal', label: '金属（Metal）', autoPromptType: 'Metal', description: '更硬、更重的鼓与吉他质感，攻击性更强。' },
  { value: 'Electronic', label: '电子（Electronic）', autoPromptType: 'Electronic', description: '合成器与律动主导，空间感和脉冲更强。' },
  { value: 'Country', label: '乡村（Country）', autoPromptType: 'Country', description: '原声质感更突出，旋律更朴素自然。' },
  { value: 'R&B/Soul', label: 'R&B/灵魂（R&B/Soul）', autoPromptType: 'R&B/Soul', description: '节奏更松弛，律动与和声更柔滑。' },
  { value: 'Ballad', label: '抒情（Ballad）', autoPromptType: 'Ballad', description: '节奏舒缓，和声柔和，强调治愈氛围。' },
  { value: 'Jazz', label: '爵士（Jazz）', autoPromptType: 'Jazz', description: '和声更复杂，律动更自由，适合小编制氛围。' },
  { value: 'World', label: '世界/民族（World）', autoPromptType: 'World', description: '民族色彩与现代编配融合，旋律线更含蓄。' },
  { value: 'Hip-Hop', label: '嘻哈（Hip-Hop）', autoPromptType: 'Hip-Hop', description: '鼓组更突出，律动更稳，适合说唱/节拍感。' },
  { value: 'Funk', label: '放克（Funk）', autoPromptType: 'Funk', description: '切分与律动更强，贝斯线更“弹”。' },
  { value: 'Soundtrack', label: '影视配乐（Soundtrack）', autoPromptType: 'Soundtrack', description: '更强调氛围与层次推进，适合“史诗/电影感”。' }
]
const ROCK_STYLE_VALUE = 'Rock'

const absoluteUrl = (url) => {
  if (!url) return ''
  if (url.startsWith('http://') || url.startsWith('https://')) return url
  return `${base.value}${url}`
}

const downloadName = (url) => {
  try {
    const u = String(url || '')
    const noQuery = u.split('?')[0]
    const name = noQuery.split('/').filter(Boolean).pop() || ''
    return name || undefined
  } catch {
    return undefined
  }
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

const prompt = ref('')
const songTitle = ref('')
const style = ref('Pop')
const rockUseLora = ref(true)
const promptAudioFile = ref(null)
const descriptions = ref('')
const generateType = ref('mixed')
const useFlashAttn = ref(true)
const lowMem = ref(true)
const selectedModelId = ref('')
const availableModels = ref([])
const isGenerating = ref(false)
const currentTaskId = ref(null)
const statusText = ref('排队中...')
const progress = ref(10)
const results = ref([])
const remainingMs = ref(GENERATE_TIMEOUT_MS)
const countdownTimer = ref(null)
const pollTimer = ref(null)
const pollErrorCount = ref(0)
const timeoutHandled = ref(false)
const notice = reactive({
  message: '',
  type: 'info'
})

const advisorInitMessage = computed(() => {
  const p = (prompt.value || '').trim()
  const s = currentStyleOption.value.label
  if (!p) return ''
  return `我准备生成一首${s}风格的运动场景配乐。请按 LeVo JSONL 的 gt_lyric 规范，把下面内容改写成分号分隔的结构串（不要 markdown）：必须包含[verse]与[chorus]，可包含[intro-medium]/[pre-chorus]/[bridge]/[final-chorus]/[outro-medium]。当前内容：${p}`
})

const currentStyleOption = computed(() => {
  return STYLE_OPTIONS.find((o) => o.value === style.value) || STYLE_OPTIONS[0]
})
const isRockStyle = computed(() => style.value === ROCK_STYLE_VALUE)

const applySuggestedPrompt = (payload) => {
  if (!payload) return
  const lyricsText = typeof payload === 'string' ? payload : payload.lyrics
  if (!lyricsText) return
  const normalized = normalizeLyrics(String(lyricsText))
  const err = validateLyrics(normalized)
  if (err) {
    prompt.value = normalized
    showNotice(err, 'warning')
    return
  }
  prompt.value = normalized
  if (typeof payload === 'object' && payload) {
    if (payload.descriptions) descriptions.value = String(payload.descriptions).trim()
    const apt = String(payload.auto_prompt_audio_type || '').trim()
    if (apt) {
      const opt = STYLE_OPTIONS.find((o) => o.value === apt)
      if (opt) style.value = opt.value
    }
  }
  showNotice('已将规范歌词与描述词一键填入', 'success')
}

const normalizeLyrics = (text) => {
  return String(text || '').replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n').map((l) => l.replace(/\s+$/g, '')).join('\n').trim()
}

const validateLyrics = (text) => {
  const s = normalizeLyrics(text)
  if (!s) return '歌词不能为空'
  if (s.includes('```') || s.includes('**') || s.includes('###')) return '歌词不要包含 Markdown（```/**/###）'
  const lines = s.split('\n').map((l) => l.trim())
  for (const l of lines) {
    if (l.startsWith('* ') || l.startsWith('- ') || /^[0-9]+\\./.test(l)) return '歌词不要使用项目符号/编号'
  }
  const lowered = s.toLowerCase()
  const semicolonMode = s.includes(';') || s.includes('；')
  if (semicolonMode) {
    const tokenCount = (s.match(/\[/g) || []).length
    if (tokenCount < 4 || tokenCount > 24) return '结构段落数量建议 4-24 段'
    if (!lowered.includes('[verse') || !lowered.includes('[chorus')) return '必须包含 [verse] 和 [chorus]'
    if (s.length > 2400) return '歌词太长，建议精简'
    return ''
  }
  const hasTag = lines.some((l) => l.startsWith('[') && l.includes(']'))
  if (!hasTag) return '歌词需要包含结构标签，如 [verse] / [chorus]'
  const nonEmpty = lines.filter((l) => !!l)
  if (nonEmpty.length < 6 || nonEmpty.length > 20) return '建议控制在 6-20 行（非空行）'
  return ''
}

const fillBasketballTemplate = () => {
  style.value = 'Rock'
  descriptions.value = '竞技场摇滚, 体育颂歌, 140bpm, 失真电吉他, 强劲鼓组, 贝斯推进, 万人合唱'
  prompt.value =
    '[intro-medium]; ' +
    '[verse] 地板的纹路记下每次呼吸. 汗水落下像鼓点敲击. 眼神交汇战术更清晰.; ' +
    '[pre-chorus] 时间绷到极限. 防守贴身不留空隙. 心跳别停在半途.; ' +
    '[chorus] 燃烧吧硬木上的火焰! 把呐喊砸向篮筐尽端! 不退缩不服输我们向前!; ' +
    '[bridge] 暂停里深呼吸. 抬头看那道光. 把疲惫重置成锋芒.; ' +
    '[final-chorus] 更猛烈的合唱. 最后一击定胜负. 把胜利唱到天亮!; ' +
    '[outro-medium]'
}

const handlePromptAudioFileChange = (event) => {
  const file = event.target?.files?.[0] || null
  if (!file) {
    promptAudioFile.value = null
    return
  }
  const name = String(file.name || '').toLowerCase()
  const dot = name.lastIndexOf('.')
  const ext = dot >= 0 ? name.slice(dot) : ''
  if (!ALLOWED_AUDIO_EXTS.has(ext)) {
    promptAudioFile.value = null
    showNotice('参考音频仅支持 .wav/.mp3/.flac/.ogg', 'warning')
    return
  }
  promptAudioFile.value = file
}

const remainText = computed(() => {
  const sec = Math.max(0, Math.ceil(remainingMs.value / 1000))
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

const noticeClass = computed(() => {
  if (notice.type === 'success') return 'bg-emerald-50 border border-emerald-100 text-emerald-700'
  if (notice.type === 'warning') return 'bg-amber-50 border border-amber-100 text-amber-700'
  if (notice.type === 'error') return 'bg-red-50 border border-red-100 text-red-700'
  return 'bg-slate-50 border border-slate-100 text-slate-700'
})

const showNotice = (message, type = 'info', durationMs) => {
  notice.message = message
  notice.type = type
  const ms =
    typeof durationMs === 'number'
      ? Math.max(500, durationMs)
      : type === 'error' || type === 'warning'
        ? 6000
        : 2200
  setTimeout(() => {
    if (notice.message === message) {
      notice.message = ''
    }
  }, ms)
}

const stopCountdown = () => {
  if (countdownTimer.value) {
    clearInterval(countdownTimer.value)
    countdownTimer.value = null
  }
}

const stopAllTimers = () => {
  stopCountdown()
  clearPollTimer()
}

const resetGenerateUi = () => {
  isGenerating.value = false
  currentTaskId.value = null
  statusText.value = '排队中...'
  progress.value = 10
  remainingMs.value = GENERATE_TIMEOUT_MS
  pollErrorCount.value = 0
  timeoutHandled.value = false
}

const forceStopGenerate = (message, type = 'warning') => {
  stopAllTimers()
  clearGenerateState()
  resetGenerateUi()
  if (message) showNotice(message, type)
}

const startCountdown = (ms = GENERATE_TIMEOUT_MS) => {
  remainingMs.value = Math.max(0, ms)
  stopCountdown()
  countdownTimer.value = setInterval(() => {
    remainingMs.value = Math.max(0, remainingMs.value - 1000)
    const ratio = 1 - remainingMs.value / GENERATE_TIMEOUT_MS
    progress.value = Math.max(10, Math.min(95, Math.floor(10 + ratio * 85)))
  }, 1000)
}

const createClientTaskId = () => {
  const now = Date.now().toString(36)
  const rand = Math.random().toString(36).slice(2, 10)
  return `web_${now}_${rand}`
}

const clearPollTimer = () => {
  if (pollTimer.value) {
    clearTimeout(pollTimer.value)
    pollTimer.value = null
  }
}

const loadGenerateState = () => {
  try {
    const raw = localStorage.getItem(REMOTE_GENERATE_STATE_KEY)
    if (!raw) return null
    const obj = JSON.parse(raw)
    if (!obj || typeof obj !== 'object') return null
    if (!obj.taskId) return null
    return obj
  } catch (e) {
    return null
  }
}

const saveGenerateState = (state) => {
  try {
    localStorage.setItem(REMOTE_GENERATE_STATE_KEY, JSON.stringify(state))
  } catch (e) {}
}

const clearGenerateState = () => {
  try {
    localStorage.removeItem(REMOTE_GENERATE_STATE_KEY)
  } catch (e) {}
}

const cancelGenerate = async () => {
  const taskId = currentTaskId.value || loadGenerateState()?.taskId
  if (!taskId) return
  try {
    saveGenerateState({
      taskId,
      startedAt: loadGenerateState()?.startedAt || Date.now(),
      status: 'canceling'
    })
    await Promise.allSettled([
      api.post(`/api/v1/music/remote/tasks/${taskId}/cancel`),
      fetch(`${REMOTE_CANCEL_BASE}/${encodeURIComponent(taskId)}`, { method: 'POST' })
    ])
    statusText.value = '正在取消生成任务...'
    showNotice('已发送取消请求，正在等待服务端确认', 'warning')
  } catch (e) {
    alert('取消失败，请稍后重试')
  }
}

watch(
  () => remainingMs.value,
  async (ms) => {
    if (!isGenerating.value) return
    if (ms > 0) return
    if (timeoutHandled.value) return
    timeoutHandled.value = true
    statusText.value = '生成超时，正在尝试取消任务...'
    showNotice('生成已超时，正在尝试取消（若隧道断开会失败）', 'warning')
    await cancelGenerate()
    setTimeout(() => {
      if (isGenerating.value && remainingMs.value <= 0) {
        forceStopGenerate('生成已超时且未收到返回，已清理状态，可重新发起', 'warning')
      }
    }, 6000)
  }
)

onBeforeUnmount(() => {
  stopCountdown()
  clearPollTimer()
})

onMounted(async () => {
  try {
    const res = await api.get('/api/v1/public/models?model_type=generation')
    availableModels.value = res.data.models || []
    if (availableModels.value.length > 0) {
      const defaultModel = availableModels.value.find(m => m.is_default)
      selectedModelId.value = defaultModel ? defaultModel.id : availableModels.value[0].id
    }
  } catch (e) {
    console.error('Failed to load models:', e)
  }

  const saved = loadGenerateState()
  if (saved?.taskId) {
    if (saved.title) songTitle.value = saved.title
    currentTaskId.value = saved.taskId
    isGenerating.value = true
    results.value = []
    statusText.value = saved.status === 'canceling' ? '正在取消生成任务...' : '正在为您谱写中...'
    const startedAt = Number(saved.startedAt || Date.now())
    const remain = GENERATE_TIMEOUT_MS - (Date.now() - startedAt)
    if (remain <= 0) {
      forceStopGenerate('检测到上次生成已超时且未完成，已清理状态', 'warning')
      return
    }
    pollErrorCount.value = 0
    timeoutHandled.value = false
    startCountdown(remain)
    pollRemoteTask(saved.taskId)
    return
  }

  const qStyle = String(route.query.style || '').trim()
  if (qStyle) style.value = qStyle
  const qPrompt = String(route.query.prompt || '').trim()
  if (qPrompt) prompt.value = qPrompt
  const qTitle = String(route.query.title || '').trim()
  if (qTitle) songTitle.value = qTitle
  const qDesc = String(route.query.descriptions || '').trim()
  if (qDesc) descriptions.value = qDesc
})

const handleGenerate = async () => {
  if (isGenerating.value || loadGenerateState()?.taskId) {
    showNotice('当前已有任务正在生成中，请等待完成或取消后再开始下一首', 'warning')
    return
  }
  if (!prompt.value || !prompt.value.trim()) return
  isGenerating.value = true
  results.value = []
  currentTaskId.value = null
  progress.value = 10
  statusText.value = '正在请求远程 3090 生成音乐...'
  pollErrorCount.value = 0
  timeoutHandled.value = false
  startCountdown()
  
  try {
    const clientTaskId = createClientTaskId()
    const normalizedLyrics = normalizeLyrics(prompt.value)
    const err = validateLyrics(normalizedLyrics)
    if (err) {
      forceStopGenerate(err, 'warning')
      return
    }
    const formData = new FormData()
    formData.append('prompt', normalizedLyrics)
    formData.append('title', songTitle.value || '')
    formData.append('style', style.value)
    if (!promptAudioFile.value) {
      formData.append('auto_prompt_audio_type', currentStyleOption.value.autoPromptType)
    }
    formData.append('descriptions', descriptions.value || '')
    formData.append('generate_type', generateType.value)
    formData.append('use_flash_attn', useFlashAttn.value ? 'true' : 'false')
    formData.append('low_mem', lowMem.value ? 'true' : 'false')
    formData.append('client_task_id', clientTaskId)
    if (promptAudioFile.value) {
      formData.append('prompt_audio_file', promptAudioFile.value)
    }
    if (isRockStyle.value) {
      formData.append('use_lora', rockUseLora.value ? 'true' : 'false')
      if (rockUseLora.value) {
        formData.append('lora_dir', 'rock')
        formData.append('lora_scale', '0.1')
      }
    }
    if (selectedModelId.value) {
      formData.append('model_id', selectedModelId.value)
    }
    const response = await api.post('/api/v1/music/remote/tasks/start', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 30000
    })
    const taskId = response.data?.data?.task_id
    if (!taskId) {
      throw new Error('任务创建失败')
    }
    currentTaskId.value = taskId
    saveGenerateState({
      taskId,
      startedAt: Date.now(),
      status: 'processing',
      prompt: prompt.value,
      title: songTitle.value || '',
      style: style.value,
      model_id: selectedModelId.value || ''
    })
    await pollRemoteTask(taskId)
  } catch (error) {
    console.error(error)
    const detail =
      error?.response?.data?.detail ||
      error?.response?.data?.message ||
      error?.message ||
      '创作请求失败'
    forceStopGenerate(String(detail), 'error')
  }
}

const pollRemoteTask = async (taskId) => {
  clearPollTimer()
  try {
    const response = await api.get(`/api/v1/music/remote/tasks/${taskId}`)
    const data = response.data?.data || {}
    const status = data.status
    pollErrorCount.value = 0
    if (status === 'processing') {
      statusText.value = 'LeVo 正在深度谱写中...'
      saveGenerateState({ ...(loadGenerateState() || {}), taskId, status: 'processing', startedAt: loadGenerateState()?.startedAt || Date.now() })
      pollTimer.value = setTimeout(() => pollRemoteTask(taskId), 1500)
      return
    }
    if (status === 'canceling') {
      statusText.value = '正在取消生成任务...'
      saveGenerateState({ ...(loadGenerateState() || {}), taskId, status: 'canceling', startedAt: loadGenerateState()?.startedAt || Date.now() })
      pollTimer.value = setTimeout(() => pollRemoteTask(taskId), 1000)
      return
    }
    if (status === 'canceled') {
      statusText.value = '已取消本次生成'
      forceStopGenerate('取消成功，远端任务已终止', 'success')
      return
    }
    if (status === 'completed') {
      statusText.value = '创作成功！'
      progress.value = 100
      const generationId = data.generation_id
      const audioUrl = data.audio_url
      results.value = [
        {
          id: `remote_${generationId || Date.now()}`,
          generation_id: generationId || null,
          source: data.source || 'vocal',
          track_type: 'LeVo Generated',
          file_url: audioUrl
        }
      ].filter((item) => !!item.file_url)
      stopAllTimers()
      isGenerating.value = false
      currentTaskId.value = null
      pollErrorCount.value = 0
      timeoutHandled.value = false
      remainingMs.value = GENERATE_TIMEOUT_MS
      clearGenerateState()
      showNotice('创作完成，已保存到数据库与历史记录', 'success')
      return
    }
    if (status === 'failed') {
      forceStopGenerate(data.error || '远程模型生成失败', 'error')
      return
    }
    pollTimer.value = setTimeout(() => pollRemoteTask(taskId), 1500)
  } catch (error) {
    console.error(error)
    pollErrorCount.value = (pollErrorCount.value || 0) + 1
    if (remainingMs.value <= 0) {
      return
    }
    if (pollErrorCount.value >= 8) {
      forceStopGenerate('轮询失败次数过多，可能是后端/隧道重启导致任务失效，已清理状态', 'error')
      return
    }
    const backoff = Math.min(6000, 1500 + pollErrorCount.value * 500)
    pollTimer.value = setTimeout(() => pollRemoteTask(taskId), backoff)
  }
}

const goEmotionAnalyze = (res) => {
  if (!res?.file_url) return
  router.push({
    path: '/emotion',
    query: {
      audio_url: res.file_url,
      auto: '1',
      generation_id: String(res.generation_id || ''),
      title: songTitle.value || ''
    }
  })
}

const downloadWorkPackage = async (res) => {
  if (!res?.generation_id) return
  try {
    const r = await api.get(`/api/v1/history/generations/${res.generation_id}/package`, { responseType: 'blob' })
    const name = downloadName(res.file_url) || `generation_${res.generation_id}`
    downloadBlob(r.data, `${name.replace(/[<>:"/\\\\|?*\\n\\r\\t]+/g, '_')}_${res.generation_id}_package.zip`)
  } catch (e) {
    showNotice(e.response?.data?.detail || '下载失败', 'error')
  }
}

</script>

<style scoped>
/* Audio player custom styles would go here */
</style>
