<template>
  <div class="flex items-center justify-center min-h-screen bg-amber-50 px-4">
    <div class="max-w-md w-full space-y-8 bg-white p-10 rounded-2xl shadow-xl border border-amber-100">
      <div class="text-center">
        <h2 class="text-3xl font-extrabold text-amber-900 tracking-tight">创建新账户</h2>
        <p class="mt-2 text-sm text-amber-600 font-medium italic">开启您的情感驱动音乐之旅</p>
      </div>
      <form class="mt-8 space-y-5" @submit.prevent="handleRegister">
        <div class="space-y-4">
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">用户名</label>
            <input v-model="form.username" type="text" required class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="您的姓名或昵称" />
          </div>
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">邮箱地址</label>
            <div class="flex gap-2">
              <input v-model="form.email" type="email" required class="appearance-none rounded-xl flex-1 px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="您的常用邮箱" />
              <button 
                type="button" 
                @click="sendCode" 
                :disabled="codeLoading || codeSent"
                class="px-4 py-3 bg-amber-100 text-amber-700 border border-amber-200 rounded-xl text-sm font-bold hover:bg-amber-200 disabled:opacity-50 transition-all"
              >
                {{ codeSent ? `已发送 (${countdown}s)` : '获取验证码' }}
              </button>
            </div>
          </div>
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">验证码</label>
            <input v-model="form.verification_code" type="text" required class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="请输入6位验证码" />
          </div>
          <div>
            <label class="block text-sm font-semibold text-amber-800 mb-1">设置密码</label>
            <input v-model="form.password" type="password" required class="appearance-none rounded-xl block w-full px-4 py-3 border border-amber-200 text-amber-900 bg-amber-50/50 focus:outline-none focus:ring-2 focus:ring-amber-500 transition-all sm:text-sm" placeholder="6-15位字母或数字" />
            <p class="mt-1 text-[10px] text-amber-600 font-medium">* 密码长度需在6-15位之间，仅限字母和数字</p>
          </div>
        </div>

        <div v-if="error" class="bg-red-50 border border-red-100 text-red-600 px-4 py-2.5 rounded-xl text-sm animate-shake font-medium">
          {{ error }}
        </div>
        <div v-if="success" class="bg-emerald-50 border border-emerald-100 text-emerald-600 px-4 py-2.5 rounded-xl text-sm font-medium">
          {{ success }}
        </div>

        <button type="submit" :disabled="loading" class="w-full flex justify-center py-3.5 px-4 border border-transparent text-sm font-bold rounded-xl text-white bg-amber-500 hover:bg-amber-600 shadow-lg shadow-amber-200 transition-all disabled:opacity-50">
          <span v-if="loading">正在为您创建...</span>
          <span v-else>立即注册</span>
        </button>

        <div class="text-center text-sm text-amber-700 font-medium">
          已有账号？ 
          <router-link to="/login" class="font-bold text-amber-600 hover:text-amber-500 transition-colors underline decoration-2 underline-offset-4">去登录</router-link>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../lib/api'

const router = useRouter()
const loading = ref(false)
const codeLoading = ref(false)
const codeSent = ref(false)
const countdown = ref(60)
const error = ref('')
const success = ref('')

const form = reactive({
  username: '',
  email: '',
  password: '',
  verification_code: ''
})

const sendCode = async () => {
  if (!form.email) {
    error.value = '请先输入邮箱'
    return
  }
  codeLoading.value = true
  error.value = ''
  try {
    const response = await api.post('/api/v1/auth/send-code', { email: form.email })
    codeSent.value = true
    
    // 如果后端返回了 debug_code，自动填入
    if (response.data.debug_code) {
      form.verification_code = response.data.debug_code
      success.value = `[调试模式] 验证码已自动填入: ${response.data.debug_code}`
    } else {
      success.value = '验证码已发送，请查收邮件'
    }
    const timer = setInterval(() => {
      countdown.value--
      if (countdown.value <= 0) {
        clearInterval(timer)
        codeSent.value = false
        countdown.value = 60
      }
    }, 1000)
  } catch (err) {
    error.value = err.response?.data?.detail || '发送验证码失败'
  } finally {
    codeLoading.value = false
  }
}

const handleRegister = async () => {
  if (form.password.length < 6 || form.password.length > 15) {
    error.value = '密码长度需在6-15位之间'
    return
  }
  if (!/^[A-Za-z0-9]+$/.test(form.password)) {
    error.value = '密码只能由字母和数字组成'
    return
  }
  
  loading.value = true
  error.value = ''
  try {
    await api.post(`/api/v1/auth/register?verification_code=${form.verification_code}`, {
      username: form.username,
      email: form.email,
      password: form.password
    })
    success.value = '注册成功！即将跳转登录...'
    setTimeout(() => router.push('/login'), 2000)
  } catch (err) {
    console.error('真正的报错细节：', err)
    error.value = err.response?.data?.detail || '注册失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-4px); }
  75% { transform: translateX(4px); }
}
.animate-shake {
  animation: shake 0.3s ease-in-out;
}
</style>
