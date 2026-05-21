<template>
  <div class="flex items-center justify-center min-h-screen bg-amber-50 px-4">
    <div class="max-w-md w-full space-y-8 bg-white p-10 rounded-2xl shadow-xl border border-amber-100">
      <div class="text-center">
        <div class="inline-flex items-center justify-center w-16 h-16 bg-amber-500 rounded-2xl shadow-lg shadow-amber-200 mb-6 animate-bounce">
          <span class="text-2xl font-black text-white">L</span>
        </div>
        <h2 class="text-3xl font-extrabold text-amber-900 tracking-tight">欢迎回来</h2>
        <p class="mt-2 text-sm text-amber-600 font-medium">请使用您的邮箱或用户名和密码登录系统</p>
      </div>
      <form class="mt-8 space-y-6" @submit.prevent="handleLogin">
        <div class="space-y-4">
          <div>
            <label for="email-address" class="block text-sm font-semibold text-amber-800 mb-1">邮箱/用户名</label>
            <input 
              v-model="form.email"
              id="email-address" 
              name="email" 
              type="text" 
              autocomplete="username" 
              required 
              class="appearance-none rounded-xl relative block w-full px-4 py-3 border border-amber-200 placeholder-amber-300 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 focus:border-transparent transition-all sm:text-sm" 
              placeholder="请输入邮箱或用户名"
            />
          </div>
          <div>
            <label for="password" class="block text-sm font-semibold text-amber-800 mb-1">登录密码</label>
            <input 
              v-model="form.password"
              id="password" 
              name="password" 
              type="password" 
              autocomplete="current-password" 
              required 
              class="appearance-none rounded-xl relative block w-full px-4 py-3 border border-amber-200 placeholder-amber-300 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 focus:border-transparent transition-all sm:text-sm" 
              placeholder="请输入您的密码"
            />
          </div>
        </div>

        <div v-if="error" class="bg-red-50 border border-red-100 text-red-600 px-4 py-3 rounded-xl text-sm animate-pulse font-medium">
          {{ error }}
        </div>

        <div class="flex items-center justify-between font-medium">
          <div class="flex items-center">
            <input id="remember-me" name="remember-me" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
            <label for="remember-me" class="ml-2 block text-sm text-amber-700 cursor-pointer">记住我</label>
          </div>
          <div class="flex items-center">
            <input id="admin-login" v-model="form.admin" name="admin-login" type="checkbox" class="h-4 w-4 text-amber-600 focus:ring-amber-500 border-amber-300 bg-amber-50 rounded cursor-pointer">
            <label for="admin-login" class="ml-2 block text-sm text-amber-700 cursor-pointer">管理员登录</label>
          </div>
          <div class="text-sm">
            <a href="#" class="font-bold text-amber-600 hover:text-amber-500 transition-colors">忘记密码？</a>
          </div>
        </div>

        <button 
          type="submit" 
          :disabled="loading"
          class="group relative w-full flex justify-center py-3.5 px-4 border border-transparent text-sm font-bold rounded-xl text-white bg-amber-500 hover:bg-amber-600 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-amber-500 transition-all shadow-lg shadow-amber-200 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <span v-if="loading" class="flex items-center">
            <svg class="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            正在登录...
          </span>
          <span v-else>立即登录</span>
        </button>

        <div class="text-center text-sm text-amber-700 font-medium">
          还没有账号？ 
          <router-link to="/register" class="font-bold text-amber-600 hover:text-amber-500 transition-colors underline decoration-2 underline-offset-4">免费注册</router-link>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'

const router = useRouter()
const authStore = useAuthStore()
const loading = ref(false)
const error = ref('')

const form = reactive({
  email: '',
  password: '',
  admin: false
})

const handleLogin = async () => {
  loading.value = true
  error.value = ''
  try {
    await authStore.login(form.email, form.password)
    if (form.admin) {
      if (authStore.isAdmin) {
        router.push('/admin')
      } else {
        await authStore.logout()
        error.value = '该账号不是管理员，无法进入管理台'
      }
      return
    }
    router.push('/')
  } catch (err) {
    error.value = err.response?.data?.detail || '登录失败，请检查您的凭据'
  } finally {
    loading.value = false
  }
}
</script>
