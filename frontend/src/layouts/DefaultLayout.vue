<template>
  <div class="min-h-screen bg-amber-50 text-amber-950 font-sans selection:bg-amber-200 selection:text-amber-900">
    <nav class="bg-white/70 backdrop-blur-md border-b border-amber-200 sticky top-0 z-50">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex justify-between h-16">
          <div class="flex items-center space-x-2">
            <div class="w-8 h-8 bg-amber-500 rounded-lg flex items-center justify-center shadow-md shadow-amber-200">
              <span class="text-xl font-bold text-white">L</span>
            </div>
            <span class="text-xl font-bold tracking-tight text-amber-900">LeVo Music</span>
          </div>
          <div class="flex items-center space-x-6">
            <router-link 
              to="/" 
              class="text-amber-700 hover:text-amber-900 transition-colors text-sm font-medium"
              active-class="text-amber-600 font-bold border-b-2 border-amber-500"
            >
              首页
            </router-link>
            <router-link 
              to="/generate" 
              class="text-amber-700 hover:text-amber-900 transition-colors text-sm font-medium"
              active-class="text-amber-600 font-bold border-b-2 border-amber-500"
            >
              创作
            </router-link>
            <router-link
              to="/history"
              class="text-amber-700 hover:text-amber-900 transition-colors text-sm font-medium"
              active-class="text-amber-600 font-bold border-b-2 border-amber-500"
            >
              历史
            </router-link>
            <router-link
              to="/emotion"
              class="text-amber-700 hover:text-amber-900 transition-colors text-sm font-medium"
              active-class="text-amber-600 font-bold border-b-2 border-amber-500"
            >
              识别
            </router-link>
            <router-link
              to="/portrait"
              class="text-amber-700 hover:text-amber-900 transition-colors text-sm font-medium"
              active-class="text-amber-600 font-bold border-b-2 border-amber-500"
            >
              画像
            </router-link>
            <router-link 
              to="/profile" 
              class="text-amber-700 hover:text-amber-900 transition-colors text-sm font-medium"
              active-class="text-amber-600 font-bold border-b-2 border-amber-500"
            >
              资料
            </router-link>
            <router-link
              v-if="isAdmin"
              to="/admin"
              class="text-amber-700 hover:text-amber-900 transition-colors text-sm font-medium"
              active-class="text-amber-600 font-bold border-b-2 border-amber-500"
            >
              管理台
            </router-link>
            <button 
              @click="handleLogout"
              class="bg-orange-100 hover:bg-orange-200 text-orange-700 px-3 py-1.5 rounded-md text-xs font-medium transition-all border border-orange-200"
            >
              登出
            </button>
          </div>
        </div>
      </div>
    </nav>
    <div v-if="banner" class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-4">
      <div class="bg-white border border-amber-100 shadow-sm rounded-2xl px-5 py-4 flex items-start justify-between gap-4">
        <div class="min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <span v-if="banner.pinned" class="px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">置顶</span>
            <span :class="levelPill(banner.level)">{{ banner.level }}</span>
            <div class="font-black text-amber-950">{{ banner.title }}</div>
          </div>
          <div class="mt-1 text-sm text-amber-800 line-clamp-2 whitespace-pre-wrap">{{ banner.content }}</div>
          <div class="mt-2">
            <router-link to="/announcements" class="text-xs font-bold text-amber-600 hover:text-amber-800 underline underline-offset-4">查看全部公告</router-link>
          </div>
        </div>
        <button @click="dismissBanner" class="px-3 py-1.5 rounded-lg text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100">
          关闭
        </button>
      </div>
    </div>
    <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <router-view v-slot="{ Component }">
        <transition name="fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'
import { api } from '../lib/api'

const router = useRouter()
const authStore = useAuthStore()

const isAdmin = computed(() => authStore.isAdmin)
const banner = ref(null)

const levelPill = (level) => {
  const l = String(level || '').toLowerCase()
  if (l === 'warning') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-200'
  if (l === 'error') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-red-50 text-red-700 border border-red-100'
  if (l === 'success') return 'px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-100'
  return 'px-2.5 py-1 rounded-full text-xs font-bold bg-slate-50 text-slate-700 border border-slate-100'
}

const fetchBanner = async () => {
  try {
    const res = await api.get('/api/v1/announcements')
    const items = res.data.items ?? []
    const dismissed = localStorage.getItem('dismissed_announcement_ids') || ''
    const dismissedSet = new Set(dismissed.split(',').filter(Boolean))
    const first = items.find((i) => !dismissedSet.has(String(i.id)))
    banner.value = first || null
  } catch (e) {
    banner.value = null
  }
}

const dismissBanner = () => {
  if (!banner.value) return
  const key = 'dismissed_announcement_ids'
  const cur = localStorage.getItem(key) || ''
  const set = new Set(cur.split(',').filter(Boolean))
  set.add(String(banner.value.id))
  localStorage.setItem(key, Array.from(set).join(','))
  banner.value = null
}

onMounted(async () => {
  if (authStore.isAuthenticated && !authStore.user) {
    try {
      await authStore.fetchMe()
    } catch (e) {
      await authStore.logout()
      router.push('/login')
    }
  }
  await fetchBanner()
})

const handleLogout = async () => {
  await authStore.logout()
  router.push('/login')
}
</script>

<style>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
